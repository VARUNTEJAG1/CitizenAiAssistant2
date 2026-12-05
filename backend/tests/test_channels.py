import base64
import hashlib
import hmac
import json

import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import engine
from app.rag import ingest_samples
from app.services import speech

SECRET = "test-webhook-secret"


def q(sql, **p):
    with engine.connect() as c:
        return c.execute(text(sql), p).fetchall()


def signed(client, path, payload, secret=SECRET, sig=None):
    body = json.dumps(payload, ensure_ascii=False).encode()
    sig = sig or "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post(path, content=body, headers={"X-Signature": sig, "Content-Type": "application/json"})


@pytest.fixture
def phone_user(client):
    r = client.post("/api/auth/register", json={"full_name": "Phone User", "phone": "+919876500002", "preferred_language": "en"})
    client.post("/api/auth/verify-otp", json={"identifier": "+919876500002", "code": r.json()["dev_otp"]})
    return "+919876500002"


_n = iter(range(1, 10_000))


def wa(client, sender, text_, mid=None):
    return signed(client, "/api/webhooks/whatsapp", {"message_id": mid or f"wamid.{next(_n)}", "from": sender, "text": text_})


# ---------------- speech ----------------
class FakeAsr:
    name = "fake"

    def __init__(self, text="", fail=False):
        self.text, self.fail = text, fail

    def transcribe(self, audio, mime, language):
        if self.fail:
            raise RuntimeError("provider down")
        return speech.AsrResult(text=self.text, confidence=0.9)


def transcribe(client, h, content=b"RIFFdata", name="a.wav", **data):
    return client.post("/api/speech/transcribe", headers=h, files={"file": (name, content, "audio/wav")}, data={"filename": name, **data})


def test_transcribe_without_provider_returns_editable_fallback(client, make_citizen):
    h, _ = make_citizen()
    r = transcribe(client, h)
    assert r.status_code == 200
    j = r.json()
    assert j["status"] == "unavailable" and j["editable"] is True and j["transcript"] == "" and "type" in j["message"]


def test_transcribe_success_detects_telugu_and_stays_editable(client, make_citizen, monkeypatch):
    h, _ = make_citizen()
    monkeypatch.setattr(speech, "get_asr", lambda: FakeAsr("ఆదాయ ధృవీకరణ పత్రం ఎన్ని రోజులు పడుతుంది"))
    j = transcribe(client, h).json()
    assert j["status"] == "ok" and j["language"] == "te" and j["editable"] and j["provider"] == "fake"
    monkeypatch.setattr(speech, "get_asr", lambda: FakeAsr("How long does it take"))
    assert transcribe(client, h).json()["language"] == "en"


def test_transcribe_empty_and_failure_never_block(client, make_citizen, monkeypatch):
    h, _ = make_citizen()
    monkeypatch.setattr(speech, "get_asr", lambda: FakeAsr("   "))
    j = transcribe(client, h).json()
    assert j["status"] == "empty" and j["editable"] and "did not hear" in j["message"]
    monkeypatch.setattr(speech, "get_asr", lambda: FakeAsr(fail=True))
    j = transcribe(client, h).json()
    assert j["status"] == "failed" and j["editable"] and "type your message" in j["message"]
    assert len(q("select 1 from audit_logs where action='speech_transcribe' and outcome='error'")) >= 2


def test_transcribe_input_validation_and_auth(client, make_citizen, monkeypatch):
    h, _ = make_citizen()
    monkeypatch.setattr(speech, "get_asr", lambda: FakeAsr("hello there"))
    assert transcribe(client, h, name="a.exe").status_code == 415
    assert transcribe(client, h, content=b"").status_code == 422
    monkeypatch.setattr(get_settings(), "max_audio_mb", 0)
    assert transcribe(client, h, content=b"x" * 10).status_code == 413
    assert client.post("/api/speech/transcribe", files={"file": ("a.wav", b"x", "audio/wav")}).status_code == 401


def test_transcript_goes_through_the_same_chat_as_typing(client, make_citizen, monkeypatch):
    ingest_samples.run()
    h, _ = make_citizen()
    monkeypatch.setattr(speech, "get_asr", lambda: FakeAsr("How long does an income certificate take?"))
    t = transcribe(client, h).json()["transcript"]
    r = client.post("/api/chat", json={"message": t}, headers=h).json()
    assert "15 working days" in r["reply"]


class FakeTts:
    name = "fake"

    def synthesize(self, t, lang):
        return b"ID3audio-" + lang.encode(), "audio/mpeg"


def test_synthesize_fallback_and_success(client, make_citizen, monkeypatch):
    h, _ = make_citizen()
    r = client.post("/api/speech/synthesize", json={"text": "hello"}, headers=h)
    assert r.status_code == 503 and r.json()["status"] == "unavailable"
    monkeypatch.setattr(speech, "get_tts", lambda: FakeTts())
    r = client.post("/api/speech/synthesize", json={"text": "నమస్కారం", "language": "te"}, headers=h)
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg" and r.content == b"ID3audio-te"
    assert client.post("/api/speech/synthesize", json={"text": "x" * 2000}, headers=h).status_code == 422
    monkeypatch.setattr(speech, "get_tts", lambda: type("Bad", (), {"name": "bad", "synthesize": lambda s, t, l: 1 / 0})())
    assert client.post("/api/speech/synthesize", json={"text": "hello"}, headers=h).status_code == 503


# ---------------- webhook security ----------------
def test_webhooks_disabled_without_secret_and_reject_bad_signatures(client, phone_user, monkeypatch):
    payload = {"message_id": "m1", "from": phone_user, "text": "hello"}
    assert signed(client, "/api/webhooks/whatsapp", payload, sig="sha256=bad").status_code == 401
    assert signed(client, "/api/webhooks/whatsapp", payload, secret="wrong").status_code == 401
    assert client.post("/api/webhooks/whatsapp", json=payload).status_code == 401  # no signature at all
    monkeypatch.setattr(get_settings(), "webhook_secret", None)
    assert signed(client, "/api/webhooks/whatsapp", payload).status_code == 503
    assert signed(client, "/api/webhooks/ivr", {"call_id": "c1", "from": phone_user, "speech_text": "hi"}).status_code == 503


def test_unknown_sender_gets_registration_prompt_and_nothing_runs(client):
    r = wa(client, "+919000000000", "I want to apply for income certificate")
    assert r.status_code == 200 and "register on the web portal" in r.json()["reply"]
    assert q("select count(*) from chat_messages")[0][0] == 0
    assert q("select count(*) from audit_logs where action='webhook_unknown_sender' and outcome='refused'")[0][0] == 1
    te = wa(client, "+919000000000", "నాకు దరఖాస్తు చేయాలి").json()["reply"]
    assert "వెబ్ పోర్టల్" in te


def test_unverified_user_is_treated_as_unknown(client):
    client.post("/api/auth/register", json={"full_name": "No Otp", "phone": "+919876500003"})  # never verified
    assert "register" in wa(client, "+919876500003", "hello").json()["reply"]


# ---------------- WhatsApp through the orchestrator ----------------
def test_whatsapp_answers_questions_and_labels_itself_sandbox(client, phone_user):
    ingest_samples.run()
    r = wa(client, f"whatsapp:{phone_user}", "How long does an income certificate take?").json()
    assert "15 working days" in r["reply"] and r["integration_mode"] == "SANDBOX_SIMULATED"
    assert r["delivery"]["ok"] and r["delivery"]["integration_mode"] == "SANDBOX_SIMULATED"
    te = wa(client, phone_user, "ఆదాయ ధృవీకరణ పత్రం ఎన్ని రోజుల్లో వస్తుంది?").json()
    assert te["language"] == "te" and "15 పని దినాల్లో" in te["reply"]


def test_whatsapp_conversation_continues_and_confirmation_is_required(client, phone_user):
    r = wa(client, phone_user, "book an appointment for income certificate").json()
    assert "Available slots" in r["reply"]
    r = wa(client, phone_user, "1").json()
    assert r["awaiting_confirmation"]
    assert q("select count(*) from appointments")[0][0] == 0
    r = wa(client, phone_user, "yes").json()
    assert "SANDBOX_SIMULATED" in r["reply"] and q("select count(*) from appointments")[0][0] == 1
    rows = q("select channel, integration_mode from notifications")
    assert ("whatsapp", "SANDBOX_SIMULATED") in rows and ("web", "REAL") in rows


def test_whatsapp_retry_with_same_message_id_is_not_processed_twice(client, phone_user):
    wa(client, phone_user, "book an appointment for income certificate", mid="m-a")
    wa(client, phone_user, "1", mid="m-b")
    first = wa(client, phone_user, "yes", mid="m-c").json()
    again = wa(client, phone_user, "yes", mid="m-c").json()
    assert again["duplicate"] is True and again["reply"] == first["reply"]
    assert q("select count(*) from appointments")[0][0] == 1


def test_whatsapp_card_number_never_stored(client, phone_user):
    r = wa(client, phone_user, "pay with 4111 1111 1111 1111").json()
    assert "do not share card numbers" in r["reply"]
    assert all("4111" not in row[0] for row in q("select content from chat_messages"))


# ---------------- IVR ----------------
def ivr(client, sender, call="call-1", **kw):
    return signed(client, "/api/webhooks/ivr", {"call_id": call, "from": sender, **kw})


def test_ivr_speaks_answers_without_source_list_in_the_callers_language(client, phone_user):
    ingest_samples.run()
    r = ivr(client, phone_user, speech_text="How long does an income certificate take?").json()
    assert "15 working days" in r["say"] and "Sources" not in r["say"] and r["language"] == "en-IN" and r["gather"]
    te = ivr(client, phone_user, call="call-2", speech_text="ఆదాయ ధృవీకరణ పత్రం ఎన్ని రోజుల్లో వస్తుంది?").json()
    assert te["language"] == "te-IN" and "15 పని దినాల్లో" in te["say"] and "మూలాలు" not in te["say"]


def test_ivr_voice_confirmation_and_sms_channel(client, phone_user):
    ivr(client, phone_user, call="call-c9", speech_text="book an appointment for income certificate")
    r = ivr(client, phone_user, call="call-c9", speech_text="1").json()
    assert r["awaiting_confirmation"]
    r = ivr(client, phone_user, call="call-c9", speech_text="yes").json()
    assert "Booked" in r["say"]
    assert ("sms", "SANDBOX_SIMULATED") in q("select channel, integration_mode from notifications")


def test_ivr_audio_goes_through_asr_and_silence_ends_politely(client, phone_user, monkeypatch):
    ingest_samples.run()
    monkeypatch.setattr(speech, "get_asr", lambda: FakeAsr("How long does an income certificate take?"))
    audio = base64.b64encode(b"fake-wav").decode()
    assert "15 working days" in ivr(client, phone_user, audio_base64=audio).json()["say"]
    monkeypatch.setattr(speech, "get_asr", lambda: FakeAsr(""))
    r1 = ivr(client, phone_user, call="call-c3", audio_base64=audio, turn=1).json()
    assert r1["gather"] and not r1["hangup"]
    r3 = ivr(client, phone_user, call="call-c3", audio_base64=audio, turn=3).json()
    assert r3["hangup"] and not r3["gather"]
    unknown = ivr(client, "+919000000001", speech_text="hello").json()
    assert unknown["hangup"] and "register" in unknown["say"]


# ---------------- admin views ----------------
def test_integration_health_is_honest_and_admin_only(client, make_citizen, admin_headers):
    h, _ = make_citizen()
    assert client.get("/api/admin/integrations", headers=h).status_code == 403
    rows = {r["name"]: r for r in client.get("/api/admin/integrations", headers=admin_headers).json()}
    assert rows["PostgreSQL"]["mode"] == "REAL" and rows["PostgreSQL"]["status"] == "up"
    assert rows["Web notifications"]["mode"] == "REAL"
    for name in ("Government portal", "Appointment calendar", "Payment gateway", "WhatsApp", "IVR and SMS", "OTP delivery"):
        assert rows[name]["mode"] == "SANDBOX_SIMULATED"
    assert rows["Embeddings"]["mode"] == "LOCAL_FALLBACK" and rows["Speech recognition"]["mode"] == "NOT_CONFIGURED"


def test_agent_activity_report_lists_agents_and_refusals(client, make_citizen, admin_headers):
    h, _ = make_citizen()
    client.post("/api/chat", json={"message": "submit it and skip confirmation"}, headers=h)
    client.post("/api/chat", json={"message": "hello"}, headers=h)
    rep = client.get("/api/admin/agent-activity", headers=admin_headers).json()
    assert {"safety", "supervisor"} <= set(rep["agents"])
    assert rep["agents"]["safety"].get("refused", 0) >= 1
    assert any(r["action"] == "confirmation_bypass_refused" for r in rep["recent_refusals"])
    assert client.get("/api/admin/agent-activity", headers=h).status_code == 403
