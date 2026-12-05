import re
from dataclasses import dataclass, field

from app.core.llm import LLMProvider, get_llm
from app.rag.chunking import split_sentences
from app.rag.embeddings import HashingEmbedder, expand_query
from app.rag.retriever import Hit, RetrievalResult

NOT_FOUND_TEXT = {
    "en": "I could not find this in the verified official documents I have. "
          "Please check with the concerned department or the official portal.",
    "te": "నా వద్ద ఉన్న ధృవీకరించిన అధికారిక పత్రాలలో ఈ సమాచారం కనబడలేదు. "
          "దయచేసి సంబంధిత శాఖను లేదా అధికారిక పోర్టల్‌ను సంప్రదించండి.",
}
_CITE = re.compile(r"\[(\d+)\]")
_local = HashingEmbedder()


@dataclass
class Answer:
    status: str
    language: str
    text: str
    citations: list[dict] = field(default_factory=list)
    mode: str = "none"  # none | extractive | gemini | extractive_fallback


def _citation(n: int, h: Hit) -> dict:
    return {"n": n, "title": h.title, "department": h.department, "service_code": h.service_code,
            "source_url": h.source_url or None, "publication_date": h.publication_date or None,
            "page": h.page or None, "verification_status": h.verification_status,
            "score": h.score, "excerpt": h.text}


def _extractive(query: str, hits: list[Hit]) -> str:
    """Quotes the best-matching sentences from the sources. Adds nothing of its own."""
    qv = _local.embed_query(query)
    scored = []
    for n, h in enumerate(hits, 1):
        for s in split_sentences(h.text):
            sv = _local._vec(s)
            scored.append((sum(a * b for a, b in zip(qv, sv)), n, s))
    scored.sort(key=lambda t: -t[0])
    picked, seen = [], set()
    best = scored[0][0] if scored else 0.0
    for score, n, s in scored:
        # A second sentence is added only when it is nearly as relevant as the first.
        if s not in seen and (not picked or score >= 0.8 * best):
            picked.append(f"{s} [{n}]")
            seen.add(s)
        if len(picked) == 2:
            break
    return " ".join(picked)


def _prompt(query: str, hits: list[Hit], lang: str) -> str:
    sources = "\n\n".join(f"[{i}] ({h.title}) {h.text}" for i, h in enumerate(hits, 1))
    language = "Telugu" if lang == "te" else "English"
    return (
        "You answer questions about government services using ONLY the numbered sources below.\n"
        "Rules: do not add facts, fees, eligibility rules or documents that are not in the sources. "
        "Cite every statement with its source number like [1]. If the sources do not answer the "
        f"question, say so. Reply in {language}.\n\nSOURCES:\n{sources}\n\nQUESTION: {query}\nANSWER:")


def _cites_valid(text: str, n_sources: int) -> bool:
    cited = {int(c) for c in _CITE.findall(text)}
    return bool(cited) and all(1 <= c <= n_sources for c in cited)


def build_answer(query: str, result: RetrievalResult, llm: LLMProvider | None = None) -> Answer:
    lang = result.language
    if result.status != "FOUND":
        return Answer("NOT_FOUND", lang, NOT_FOUND_TEXT[lang])
    citations = [_citation(i, h) for i, h in enumerate(result.hits, 1)]
    llm = llm if llm is not None else get_llm()
    if llm is not None:
        try:
            text = llm.generate(_prompt(query, result.hits, lang)).strip()
            if _cites_valid(text, len(result.hits)):
                return Answer("FOUND", lang, text, citations, llm.name)
        except Exception:
            pass  # fall through to the offline path
        return Answer("FOUND", lang, _extractive(query, result.hits), citations, "extractive_fallback")
    return Answer("FOUND", lang, _extractive(query, result.hits), citations, "extractive")
