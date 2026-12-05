"""Ingest sample_docs/ for development: python -m app.rag.ingest_samples

The sample documents are invented, and the script marks them 'verified' so the RAG engine can be
exercised end to end. Real documents must be uploaded through the admin portal and verified by an admin.
"""
import json
from pathlib import Path

from sqlalchemy import func, select

from app.core.db import SessionLocal
from app.models import KnowledgeDocument
from app.rag.embeddings import get_embedder
from app.rag.ingest import ingest_file
from app.rag.store import get_collection

SAMPLE_DIR = Path(__file__).resolve().parents[3] / "sample_docs"


def run() -> int:
    manifest = json.loads((SAMPLE_DIR / "manifest.json").read_text(encoding="utf-8"))
    added = 0
    with SessionLocal() as db:
        for m in manifest:
            if db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.title == m["title"])):
                continue
            ingest_file(db, SAMPLE_DIR / m["file"], title=m["title"], department=m["department"],
                        service_code=m["service_code"], language=m["language"], verification_status="verified")
            added += 1
    print(f"Ingested {added} new sample documents ({len(manifest)} in manifest)")
    return added



def run_if_empty() -> None:
    with SessionLocal() as db:
        if db.scalar(select(KnowledgeDocument).limit(1)) is not None:
            return
    run()



def ensure_samples() -> None:
    """Startup helper for demos. Loads the samples if the knowledge base is empty, and rebuilds them if the
    database kept its records but the vector index was lost (for example a host with no persistent disk)."""
    manifest = json.loads((SAMPLE_DIR / "manifest.json").read_text(encoding="utf-8"))
    titles = {m["title"] for m in manifest}
    with SessionLocal() as db:
        have = db.scalar(select(func.count()).select_from(KnowledgeDocument))
        vectors = get_collection(get_embedder()).count()
        if have and vectors:
            return
        if have:
            for doc in db.scalars(select(KnowledgeDocument).where(KnowledgeDocument.title.in_(titles))):
                db.delete(doc)
            db.commit()
    run()


if __name__ == "__main__":
    run()
