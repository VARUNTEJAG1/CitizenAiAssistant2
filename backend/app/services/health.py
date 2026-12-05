from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.rag.store import get_collection
from app.rag.embeddings import get_embedder
from app.services.documents import ocr_available


def integration_health(db: Session) -> list[dict]:
    """Honest inventory: REAL means it talks to a real system or our own storage; SANDBOX_SIMULATED means
    the behaviour is simulated; LOCAL_FALLBACK means a real computation that is not the production-grade
    provider; NOT_CONFIGURED means the feature is off."""
    s = get_settings()
    out = []

    def add(name, mode, status, detail=""):
        out.append({"name": name, "mode": mode, "status": status, "detail": detail})

    try:
        db.execute(text("select 1"))
        add("PostgreSQL", "REAL", "up")
    except Exception as e:
        add("PostgreSQL", "REAL", "down", type(e).__name__)
    try:
        add("ChromaDB vector store", "REAL", "up", f"{get_collection(get_embedder()).count()} chunks indexed")
    except Exception as e:
        add("ChromaDB vector store", "REAL", "down", type(e).__name__)
    gem = bool(s.gemini_api_key)
    add("Embeddings", "REAL" if s.embedding_provider == "gemini" and gem else "LOCAL_FALLBACK",
        "configured" if s.embedding_provider == "gemini" and gem else "offline hashing",
        "Gemini embeddings" if s.embedding_provider == "gemini" and gem else "English and Telugu lexical matching only")
    add("LLM answers", "REAL" if s.llm_provider == "gemini" and gem else "LOCAL_FALLBACK",
        "configured" if s.llm_provider == "gemini" and gem else "extractive",
        "Gemini" if s.llm_provider == "gemini" and gem else "answers quote the sources directly")
    asr_on = s.asr_provider == "whisper" or (s.asr_provider == "gemini" and gem)
    add("Speech recognition", "REAL" if asr_on else "NOT_CONFIGURED", "configured" if asr_on else "off",
        s.asr_provider if asr_on else "web app falls back to typing")
    add("Text to speech", "REAL" if s.tts_provider == "gtts" else "NOT_CONFIGURED",
        "configured" if s.tts_provider == "gtts" else "off",
        "gTTS" if s.tts_provider == "gtts" else "web app falls back to browser speech")
    ocr = ocr_available()
    add("OCR (Tesseract)", "REAL" if ocr else "NOT_CONFIGURED", "up" if ocr else "missing",
        "English and Telugu" if ocr else "images and scanned PDFs cannot be read")
    add("Web notifications", "REAL", "up", "stored in PostgreSQL")
    if s.auth_mode == "password":
        add("Sign-in", "REAL", "password", "email or phone plus password; phone and email ownership is not verified")
    else:
        add("OTP delivery", "SANDBOX_SIMULATED", "simulated", "codes are logged or echoed, not sent")
    add("Government portal", "SANDBOX_SIMULATED", "simulated", "no real filing happens")
    add("Appointment calendar", "SANDBOX_SIMULATED", "simulated", "generated slots")
    add("Payment gateway", "SANDBOX_SIMULATED", "simulated", "test mode, no money moves")
    add("WhatsApp", "SANDBOX_SIMULATED", "simulated" if s.webhook_secret else "disabled",
        "signed webhook, outbound messages are not delivered" if s.webhook_secret else "WEBHOOK_SECRET not set")
    add("IVR and SMS", "SANDBOX_SIMULATED", "simulated" if s.webhook_secret else "disabled",
        "signed webhook, SMS is not delivered" if s.webhook_secret else "WEBHOOK_SECRET not set")
    return out
