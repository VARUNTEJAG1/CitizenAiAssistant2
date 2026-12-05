import uuid
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.models import KnowledgeDocument
from app.rag.chunking import chunk_text
from app.rag.embeddings import get_embedder
from app.rag.lang import detect_language
from app.rag.loaders import SUPPORTED, load_pages
from app.rag.store import delete_document, get_collection


class IngestError(ValueError):
    pass


def ingest_file(
    db: Session, path: str | Path, *, title: str, department: str, service_code: str | None = None,
    source_url: str | None = None, publication_date: date | None = None, language: str | None = None,
    verification_status: str = "unverified", uploaded_by: uuid.UUID | None = None,
) -> KnowledgeDocument:
    path = Path(path)
    if path.suffix.lower() not in SUPPORTED:
        raise IngestError(f"Unsupported file type: {path.suffix}")
    pages = load_pages(path)
    pieces = [(pg, c) for pg, text in pages for c in chunk_text(text)]
    if not pieces:
        raise IngestError("No readable text found in the file")
    language = language or detect_language(" ".join(c for _, c in pieces[:5]))

    doc = KnowledgeDocument(
        title=title, department=department, service_code=service_code, source_url=source_url,
        publication_date=publication_date, language=language, verification_status=verification_status,
        file_path=str(path), uploaded_by=uploaded_by)
    db.add(doc)
    db.flush()

    embedder = get_embedder()
    try:
        vectors = embedder.embed_documents([f"{title}\n{c}" for _, c in pieces])
        meta = {"doc_id": str(doc.id), "title": title, "department": department,
                "service_code": service_code or "", "source_url": source_url or "",
                "publication_date": publication_date.isoformat() if publication_date else "",
                "language": language}
        get_collection(embedder).add(
            ids=[f"{doc.id}:{i}" for i in range(len(pieces))],
            documents=[c for _, c in pieces], embeddings=vectors,
            metadatas=[{**meta, "page": pg or 0, "chunk_index": i} for i, (pg, _) in enumerate(pieces)])
    except Exception:
        db.rollback()
        delete_document(embedder, str(doc.id))
        raise
    doc.chunk_count = len(pieces)
    doc.ingested_at = datetime.now(timezone.utc)
    db.commit()
    return doc


def remove_document(db: Session, doc: KnowledgeDocument) -> None:
    delete_document(get_embedder(), str(doc.id))
    db.delete(doc)
    db.commit()
