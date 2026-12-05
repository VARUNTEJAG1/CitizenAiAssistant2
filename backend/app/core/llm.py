from abc import ABC, abstractmethod

import httpx

from app.core.config import get_settings


class LLMProvider(ABC):
    name: str

    @abstractmethod
    def generate(self, prompt: str) -> str: ...


class GeminiLLM(LLMProvider):
    """Gemini over REST. Needs GEMINI_API_KEY and network access."""

    name = "gemini"

    def __init__(self, api_key: str, model: str):
        self.model = model
        self.client = httpx.Client(
            base_url="https://generativelanguage.googleapis.com/v1beta",
            headers={"x-goog-api-key": api_key}, timeout=60)

    def generate(self, prompt: str) -> str:
        r = self.client.post(f"/models/{self.model}:generateContent", json={
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1}})
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def get_llm() -> LLMProvider | None:
    """None means no LLM is configured and callers must use their offline path."""
    s = get_settings()
    if s.llm_provider == "gemini":
        if not s.gemini_api_key:
            raise RuntimeError("LLM_PROVIDER=gemini requires GEMINI_API_KEY")
        return GeminiLLM(s.gemini_api_key, s.gemini_chat_model)
    return None
