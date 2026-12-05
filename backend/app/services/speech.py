import base64
import io
from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from app.core.config import get_settings


@dataclass
class AsrResult:
    text: str
    confidence: float | None = None
    language: str | None = None


class AsrProvider(ABC):
    name: str

    @abstractmethod
    def transcribe(self, audio: bytes, mime: str, language: str | None) -> AsrResult: ...


class GeminiAsr(AsrProvider):
    """Transcription with Gemini audio input. Handles English and Telugu. Needs GEMINI_API_KEY and network."""

    name = "gemini"

    def __init__(self, api_key: str, model: str):
        self.model = model
        self.client = httpx.Client(base_url="https://generativelanguage.googleapis.com/v1beta",
                                   headers={"x-goog-api-key": api_key}, timeout=90)

    def transcribe(self, audio, mime, language):
        hint = {"te": "Telugu", "en": "English"}.get(language or "", "English or Telugu")
        prompt = (f"Transcribe this audio exactly as spoken. The language is {hint}. Write Telugu in Telugu script. "
                  "Return only the transcript. If there is no speech, return an empty string.")
        r = self.client.post(f"/models/{self.model}:generateContent", json={"contents": [{"role": "user", "parts": [
            {"text": prompt}, {"inline_data": {"mime_type": mime, "data": base64.b64encode(audio).decode()}}]}],
            "generationConfig": {"temperature": 0}})
        r.raise_for_status()
        return AsrResult(text=r.json()["candidates"][0]["content"]["parts"][0]["text"].strip())


class WhisperAsr(AsrProvider):
    """Local faster-whisper. Optional: pip install faster-whisper. The model downloads on first use."""

    name = "whisper"
    _model = None

    def transcribe(self, audio, mime, language):
        from faster_whisper import WhisperModel
        if WhisperAsr._model is None:
            WhisperAsr._model = WhisperModel(get_settings().whisper_model, compute_type="int8")
        segments, info = WhisperAsr._model.transcribe(io.BytesIO(audio), language=language, vad_filter=True)
        text = " ".join(s.text.strip() for s in segments).strip()
        return AsrResult(text=text, confidence=round(float(info.language_probability), 3), language=info.language)


def get_asr() -> AsrProvider | None:
    s = get_settings()
    if s.asr_provider == "gemini" and s.gemini_api_key:
        return GeminiAsr(s.gemini_api_key, s.gemini_chat_model)
    if s.asr_provider == "whisper":
        return WhisperAsr()
    return None


class TtsProvider(ABC):
    name: str

    @abstractmethod
    def synthesize(self, text: str, language: str) -> tuple[bytes, str]: ...


class GttsProvider(TtsProvider):
    """gTTS speaks English and Telugu. Needs network access to Google's text-to-speech service."""

    name = "gtts"

    def synthesize(self, text, language):
        from gtts import gTTS
        buf = io.BytesIO()
        gTTS(text=text, lang="te" if language == "te" else "en").write_to_fp(buf)
        return buf.getvalue(), "audio/mpeg"


def get_tts() -> TtsProvider | None:
    return GttsProvider() if get_settings().tts_provider == "gtts" else None
