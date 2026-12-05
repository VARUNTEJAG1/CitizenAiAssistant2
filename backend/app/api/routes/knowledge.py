import re
import uuid
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import AdminUser
from app.core.config import get_settings
from app.core.db import get_db
from app.models import KnowledgeDocument, User
from app.rag.ingest import IngestError, ingest_file, remove_document
from app.rag.loaders import SUPPORTED
from app.schemas.service import KnowledgeDocOut
from app.services.audit import log_event

router = APIRouter(prefix="/api/admin/knowledge-documents", tags=["knowledge"])


@router.post("", response_model=KnowledgeDocOut, status_code=201)
async def upload_knowledge(
    file: UploadFile = File(...), title: str = Form(...), department: str = Form(...),
    service_code: str | None = Form(default=None), source_url: str | None = Form(default=None),
    publication_date: date | None = Form(default=None),
    language: str | None = Form(default=None, pattern="^(en|te)$"),
    admin: User = AdminUser, db: Session = Depends(get_db),
):
    s = get_settings()
    ext = Path(file.filename or "").suffix.lower()
    if ext not in SUPPORTED:
        raise HTTPException(415, f"Unsupported file type. Allowed: {sorted(SUPPORTED)}")
    content = await file.read(s.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > s.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File larger than {s.max_upload_mb} MB")
    folder = Path(s.upload_dir) / "knowledge"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}{ext}"
    path.write_bytes(content)
    try:
        # New documents start unverified and are not used for answers until an admin verifies them.
        doc = ingest_file(db, path, title=title, department=department, service_code=service_code,
                          source_url=source_url, publication_date=publication_date, language=language,
                          uploaded_by=admin.id)
    except Exception as e:
        path.unlink(missing_ok=True)
        if isinstance(e, IngestError):
            raise HTTPException(422, str(e))
        raise HTTPException(422, "Could not read this file") from e
    log_event(db, action="knowledge_ingested", actor_type="admin", user_id=admin.id,
              entity_type="knowledge_document", entity_id=doc.id, details={"chunks": doc.chunk_count})
    return doc


@router.delete("/{doc_id}", status_code=204)
def delete_knowledge(doc_id: uuid.UUID, admin: User = AdminUser, db: Session = Depends(get_db)):
    doc = db.get(KnowledgeDocument, doc_id)
    if doc is None:
        raise HTTPException(404, "Knowledge document not found")
    if doc.file_path:
        Path(doc.file_path).unlink(missing_ok=True)
    remove_document(db, doc)
    log_event(db, action="knowledge_deleted", actor_type="admin", user_id=admin.id,
              entity_type="knowledge_document", entity_id=doc_id)
