from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.config import get_settings
from app.core.db import get_db
from app.models import User
from app.rag.lang import detect_language
from app.services import speech
from app.services.audit import log_event

router = APIRouter(prefix="/api/speech", tags=["speech"])

AUDIO_TYPES = {".webm": "audio/webm", ".ogg": "audio/ogg", ".wav": "audio/wav", ".mp3": "audio/mpeg",
               ".m4a": "audio/mp4", ".mp4": "audio/mp4"}


@router.post("/transcribe")
async def transcribe(file: bytes = File(...), filename: str = Form("recording.webm"),
                     language: str | None = Form(default=None, pattern="^(en|te)$"),
                     user: User = CurrentUser, db: Session = Depends(get_db)):
    """Speech to text. Always returns an editable transcript field: the citizen corrects it, then sends it
    through /api/chat. Soft failures return 200 with a status so the UI can fall back to typing."""
    s = get_settings()
    ext = Path(filename).suffix.lower()
    if ext not in AUDIO_TYPES:
        raise HTTPException(415, f"Unsupported audio type. Allowed: {sorted(AUDIO_TYPES)}")
    if not file:
        raise HTTPException(422, "Empty recording")
    if len(file) > s.max_audio_mb * 1024 * 1024:
        raise HTTPException(413, f"Recording larger than {s.max_audio_mb} MB")
    asr = speech.get_asr()
    base = {"transcript": "", "language": language or user.preferred_language, "editable": True, "confidence": None}
    if asr is None:
        log_event(db, action="speech_transcribe", actor_type="user", user_id=user.id, outcome="error",
                  details={"status": "unavailable"})
        return {**base, "status": "unavailable", "provider": None,
                "message": "Speech recognition is not configured on this server. Please type your message."}
    try:
        res = asr.transcribe(file, AUDIO_TYPES[ext], language)
    except Exception as e:  # provider down, bad audio, quota: never block the citizen
        log_event(db, action="speech_transcribe", actor_type="user", user_id=user.id, outcome="error",
                  details={"status": "failed", "provider": asr.name, "error": type(e).__name__})
        return {**base, "status": "failed", "provider": asr.name,
                "message": "I could not understand the recording. Please try again or type your message."}
    text = res.text.strip()
    status = "ok" if text else "empty"
    log_event(db, action="speech_transcribe", actor_type="user", user_id=user.id,
              outcome="success" if text else "error", details={"status": status, "provider": asr.name,
                                                               "characters": len(text)})
    return {**base, "status": status, "provider": asr.name, "transcript": text,
            "language": detect_language(text) if text else base["language"], "confidence": res.confidence,
            "message": None if text else "I did not hear any speech. Please try again or type your message."}


class SynthIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    language: str = Field(default="en", pattern="^(en|te)$")


@router.post("/synthesize")
def synthesize(body: SynthIn, user: User = CurrentUser, db: Session = Depends(get_db)):
    """Text to speech. If server-side TTS is unavailable the response is 503 and the web app speaks the
    reply with the browser's built-in speech synthesis instead."""
    tts = speech.get_tts()
    if tts is None:
        return JSONResponse(status_code=503, content={"status": "unavailable",
                                                       "detail": "Server text-to-speech is not configured."})
    try:
        audio, mime = tts.synthesize(body.text, body.language)
    except Exception as e:
        log_event(db, action="speech_synthesize", actor_type="user", user_id=user.id, outcome="error",
                  details={"provider": tts.name, "error": type(e).__name__})
        return JSONResponse(status_code=503, content={"status": "failed", "detail": "Text-to-speech failed."})
    return Response(content=audio, media_type=mime)
