import hashlib
import math
import re
import unicodedata
from abc import ABC, abstractmethod

import httpx

from app.core.config import get_settings

_STOP = {"the", "a", "an", "is", "are", "of", "to", "in", "for", "and", "or", "on", "at", "be", "it", "i",
         "do", "does", "what", "how", "my", "can", "will", "by", "with", "this", "that", "as", "from"}
_WORD = re.compile(r"[\w\u0c00-\u0c7f]+", re.UNICODE)


# Offline path only. A lexical embedder cannot tell that "how long" asks about "processing time", so
# common citizen question phrasings are mapped to the section labels official documents use. The
# expansion only appends words, and only in the language of the question. Gemini does not need it.
_INTENTS = [
    (r"\bhow (long|many days|much time|soon)\b|\btime\b|\bduration\b|\bdays\b",
     r"ఎన్ని రోజుల|ఎంత సమయం|ఎంత కాలం|ఎన్ని రోజులు",
     "processing time working days", "ప్రాసెసింగ్ సమయం పని దినాల్లో"),
    (r"\bdocuments?\b|\bpapers?\b|\bproofs?\b|\bwhat (do|should) i (need|bring|submit)\b",
     r"పత్రాలు", "required documents", "అవసరమైన పత్రాలు"),
    (r"\bfees?\b|\bcost\b|\bcharges?\b|\bpay\b|\bprice\b|\bhow much\b",
     r"రుసుము|ఫీజు|ఎంత ఖర్చు", "fee charged", "రుసుము"),
    (r"\bvalid(ity)?\b|\bexpir\w*\b", r"చెల్లుబాటు|చెల్లుతుంది", "validity valid months", "చెల్లుబాటు"),
    (r"\beligib\w*\b|\bwho can\b|\bqualif\w*\b|\bcan i apply\b", r"అర్హత",
     "eligibility may apply", "అర్హత"),
]


def expand_query(text: str) -> str:
    from app.rag.lang import detect_language
    te = detect_language(text) == "te"
    low = text.lower()
    extra = [words_te if te else words_en
             for pat_en, pat_te, words_en, words_te in _INTENTS if re.search(pat_te if te else pat_en, low)]
    return f"{text} {' '.join(extra)}" if extra else text


class EmbeddingProvider(ABC):
    name: str

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    @abstractmethod
    def embed_query(self, text: str) -> list[float]: ...


class HashingEmbedder(EmbeddingProvider):
    """Offline embedder: hashed character n-grams. Works for English and Telugu script, but it is
    lexical, so it cannot match a query in one language to a document in another."""

    name = "hashing"
    dim = 1024

    def _vec(self, text: str) -> list[float]:
        text = unicodedata.normalize("NFC", text).lower()
        counts: dict[int, float] = {}
        for word in _WORD.findall(text):
            if word in _STOP:
                continue
            padded = f" {word} "
            feats = [("w", word)] + [("c", padded[i:i + n]) for n in (3, 4) for i in range(len(padded) - n + 1)]
            for kind, f in feats:
                h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=4).digest(), "big")
                idx = h % self.dim
                weight = 4.0 if kind == "w" else 1.0
                counts[idx] = counts.get(idx, 0.0) + weight
        vec = [0.0] * self.dim
        for i, c in counts.items():
            vec[i] = 1.0 + math.log(c)
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(expand_query(text))


class GeminiEmbedder(EmbeddingProvider):
    """Gemini embeddings over REST. Multilingual, so English queries can match Telugu documents.
    Needs GEMINI_API_KEY and network access."""

    name = "gemini"

    def __init__(self, api_key: str, model: str):
        self.model = model
        self.client = httpx.Client(
            base_url="https://generativelanguage.googleapis.com/v1beta",
            headers={"x-goog-api-key": api_key}, timeout=60)

    def _batch(self, texts: list[str], task: str) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), 100):
            reqs = [{"model": f"models/{self.model}", "content": {"parts": [{"text": t}]}, "taskType": task}
                    for t in texts[i:i + 100]]
            r = self.client.post(f"/models/{self.model}:batchEmbedContents", json={"requests": reqs})
            r.raise_for_status()
            out.extend(e["values"] for e in r.json()["embeddings"])
        return out

    def embed_documents(self, texts):
        return self._batch(texts, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text):
        return self._batch([text], "RETRIEVAL_QUERY")[0]


def get_embedder() -> EmbeddingProvider:
    s = get_settings()
    if s.embedding_provider == "gemini":
        if not s.gemini_api_key:
            raise RuntimeError("EMBEDDING_PROVIDER=gemini requires GEMINI_API_KEY")
        return GeminiEmbedder(s.gemini_api_key, s.gemini_embed_model)
    return HashingEmbedder()
