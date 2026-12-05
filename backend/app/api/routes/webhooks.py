import hashlib
import hmac
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters import ivr_sandbox, whatsapp_sandbox
from app.core.config import get_settings
from app.core.db import get_db
from app.models import User
from app.rag.lang import detect_language
from app.services import chat as chat_svc
from app.services import speech
from app.services.audit import log_event

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])
NS = uuid.UUID("6f1c3b52-6c0e-4c53-9a53-0f2f6f0f6a11")

UNKNOWN = {
    "en": "I could not find an account for this number. Please register on the web portal with this phone number first.",
    "te": "ఈ నంబర్‌కు ఖాతా కనబడలేదు. దయచేసి ముందు ఈ ఫోన్ నంబర్‌తో వెబ్ పోర్టల్‌లో నమోదు చేసుకోండి.",
}


async def verified_body(request: Request) -> bytes:
    """Every webhook call must carry X-Signature: sha256=<HMAC-SHA256 of the raw body with WEBHOOK_SECRET>."""
    secret = get_settings().webhook_secret
    if not secret:
        raise HTTPException(503, "Webhooks are disabled until WEBHOOK_SECRET is configured")
    body = await request.body()
    given = request.headers.get("X-Signature", "")
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(given, expected):
        raise HTTPException(401, "Invalid webhook signature")
    return body


def _phone(raw: str) -> str:
    return re.sub(r"^(whatsapp:)", "", raw.strip()).replace(" ", "")


def _sender(db: Session, raw: str, channel: str) -> User | None:
    user = db.scalar(select(User).where(User.phone == _phone(raw)))
    if user is None or not user.is_active or not user.is_verified:
        log_event(db, action="webhook_unknown_sender", actor_type="system", agent="safety", outcome="refused",
                  details={"channel": channel})
        return None
    return user


class WhatsAppIn(BaseModel):
    message_id: str = Field(min_length=3, max_length=100)
    sender: str = Field(alias="from", min_length=5, max_length=40)
    text: str = Field(min_length=1, max_length=2000)

    model_config = {"populate_by_name": True}


class IvrIn(BaseModel):
    call_id: str = Field(min_length=3, max_length=100)
    sender: str = Field(alias="from", min_length=5, max_length=40)
    speech_text: str | None = Field(default=None, max_length=2000)
    audio_base64: str | None = None
    audio_mime: str = "audio/wav"
    turn: int = 1

    model_config = {"populate_by_name": True}


@router.post("/whatsapp")
async def whatsapp(request: Request, db: Session = Depends(get_db)):
    """SANDBOX_SIMULATED WhatsApp inbound. Routed through the same LangGraph orchestrator as the web chat."""
    raw = await verified_body(request)
    try:
        msg = WhatsAppIn.model_validate_json(raw)
    except Exception:
        raise HTTPException(422, "Invalid payload")
    user = _sender(db, msg.sender, "whatsapp")
    if user is None:
        lang = detect_language(msg.text)
        return {"reply": UNKNOWN[lang], "to": _phone(msg.sender), "integration_mode": "SANDBOX_SIMULATED",
                "delivery": whatsapp_sandbox.send_message(_phone(msg.sender), UNKNOWN[lang])}
    seen = chat_svc.find_by_message_id(db, user, msg.message_id)
    if seen is not None:  # a provider retry: return the earlier answer instead of acting twice
        reply = chat_svc.reply_after(db, user, seen)
        return {"reply": reply, "to": user.phone, "duplicate": True, "integration_mode": "SANDBOX_SIMULATED"}
    conv = str(uuid.uuid5(NS, f"whatsapp:{user.id}"))
    out = chat_svc.run_turn(db, user, msg.text, conv, "whatsapp", meta={"message_id": msg.message_id})
    log_event(db, action="webhook_whatsapp", actor_type="system", user_id=user.id, details={"intent": out["intent"]})
    return {"reply": out["reply"], "to": user.phone, "language": out["language"],
            "awaiting_confirmation": out["awaiting_confirmation"], "integration_mode": "SANDBOX_SIMULATED",
            "delivery": whatsapp_sandbox.send_message(user.phone, out["reply"])}


def _spoken(reply: str) -> str:
    """Voice callers do not need the source list; it is read out as noise."""
    return re.sub(r"\n(Sources|మూలాలు):.*", "", reply, flags=re.S).strip()


@router.post("/ivr")
async def ivr(request: Request, db: Session = Depends(get_db)):
    """SANDBOX_SIMULATED IVR turn. Takes text already transcribed by the IVR provider, or audio that goes
    through our ASR, and returns what to say next."""
    raw = await verified_body(request)
    try:
        call = IvrIn.model_validate_json(raw)
    except Exception:
        raise HTTPException(422, "Invalid payload")
    user = _sender(db, call.sender, "ivr")
    if user is None:
        return {"say": UNKNOWN["en"], "language": "en-IN", "gather": False, "hangup": True,
                "integration_mode": "SANDBOX_SIMULATED"}
    text = (call.speech_text or "").strip()
    if not text and call.audio_base64:
        import base64
        asr = speech.get_asr()
        try:
            text = asr.transcribe(base64.b64decode(call.audio_base64), call.audio_mime, None).text.strip() if asr else ""
        except Exception:
            text = ""
    if not text:  # nothing understood: ask again, and hang up politely after repeated failures
        again = call.turn < 3
        return {"say": "Sorry, I did not catch that. Please say it again." if again else "Sorry, I could not hear you. Goodbye.",
                "language": "en-IN", "gather": again, "hangup": not again, "integration_mode": "SANDBOX_SIMULATED"}
    conv = str(uuid.uuid5(NS, f"ivr:{call.call_id}"))
    out = chat_svc.run_turn(db, user, text, conv, "ivr", meta={"call_id": call.call_id})
    log_event(db, action="webhook_ivr", actor_type="system", user_id=user.id, details={"intent": out["intent"]})
    return {"say": _spoken(out["reply"]), "language": "te-IN" if out["language"] == "te" else "en-IN", "gather": True,
            "hangup": False, "awaiting_confirmation": out["awaiting_confirmation"],
            "integration_mode": "SANDBOX_SIMULATED"}
