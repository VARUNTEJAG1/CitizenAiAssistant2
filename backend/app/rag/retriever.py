import uuid
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import KnowledgeDocument
from app.rag.embeddings import get_embedder
from app.rag.lang import detect_language
from app.rag.service_match import infer_service_code
from app.rag.store import get_collection


@dataclass
class Hit:
    text: str
    score: float
    doc_id: str
    title: str
    department: str
    service_code: str
    source_url: str
    publication_date: str
    page: int
    verification_status: str
    language: str


@dataclass
class RetrievalResult:
    status: str  # FOUND | NOT_FOUND
    language: str
    hits: list[Hit] = field(default_factory=list)
    embedding_provider: str = ""
    service_scope: str | None = None


def _where(language: str | None, service_code: str | None, department: str | None) -> dict | None:
    conds = [{k: v} for k, v in (("language", language), ("service_code", service_code),
                                 ("department", department)) if v]
    if not conds:
        return None
    return conds[0] if len(conds) == 1 else {"$and": conds}


def _search(db, embedder, qvec, where, k, min_score, only_verified) -> list[Hit]:
    col = get_collection(embedder)
    if col.count() == 0:
        return []
    res = col.query(query_embeddings=[qvec], n_results=min(k * 4, col.count()), where=where)
    ids = [uuid.UUID(m["doc_id"]) for m in res["metadatas"][0]]
    docs = {d.id: d for d in db.query(KnowledgeDocument).filter(KnowledgeDocument.id.in_(set(ids))).all()}
    hits: list[Hit] = []
    for text, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        score = 1.0 - dist
        doc = docs.get(uuid.UUID(meta["doc_id"]))
        if doc is None or score < min_score:
            continue
        # Status is read from the database, so an admin change applies immediately.
        if only_verified and doc.verification_status != "verified":
            continue
        hits.append(Hit(text=text, score=round(score, 4), doc_id=meta["doc_id"], title=doc.title,
                        department=doc.department, service_code=doc.service_code or "",
                        source_url=doc.source_url or "",
                        publication_date=doc.publication_date.isoformat() if doc.publication_date else "",
                        page=meta.get("page", 0), verification_status=doc.verification_status,
                        language=doc.language))
        if len(hits) == k:
            break
    return hits


def retrieve(db: Session, query: str, *, language: str | None = None, service_code: str | None = None,
             department: str | None = None, k: int = 4, only_verified: bool = True) -> RetrievalResult:
    lang = language or detect_language(query)
    service_code = service_code or infer_service_code(db, query)
    embedder = get_embedder()
    qvec = embedder.embed_query(query)
    min_score = get_settings().rag_min_score
    # Prefer documents in the citizen's language; widen only if nothing qualifies.
    for lang_filter in (lang, None):
        hits = _search(db, embedder, qvec, _where(lang_filter, service_code, department), k, min_score,
                       only_verified)
        if hits:
            return RetrievalResult("FOUND", lang, hits, embedder.name, service_code)
    return RetrievalResult("NOT_FOUND", lang, [], embedder.name, service_code)
