import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.config import get_settings
from app.core.db import get_db
from app.models import ApplicationDraft, Document, User
from app.schemas.records import DocumentOut
from app.services.audit import log_event
from app.services.documents import process_document

router = APIRouter(prefix="/api/documents", tags=["documents"])

# extension -> (content types, magic-byte check)
ALLOWED = {
    ".pdf": ({"application/pdf"}, lambda b: b.startswith(b"%PDF")),
    ".png": ({"image/png"}, lambda b: b.startswith(b"\x89PNG")),
    ".jpg": ({"image/jpeg"}, lambda b: b.startswith(b"\xff\xd8")),
    ".jpeg": ({"image/jpeg"}, lambda b: b.startswith(b"\xff\xd8")),
    ".docx": ({"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
              lambda b: b.startswith(b"PK")),
}


def _own(db: Session, user: User, doc_id: uuid.UUID) -> Document:
    doc = db.get(Document, doc_id)
    if doc is None or doc.user_id != user.id:
        raise HTTPException(404, "Document not found")
    return doc


@router.post("", response_model=DocumentOut, status_code=201)
async def upload(
    file: UploadFile = File(...), doc_type: str | None = Form(default=None),
    draft_id: uuid.UUID | None = Form(default=None),
    user: User = CurrentUser, db: Session = Depends(get_db),
):
    s = get_settings()
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(415, f"Unsupported file type. Allowed: {sorted(ALLOWED)}")
    content = await file.read(s.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > s.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File larger than {s.max_upload_mb} MB")
    if not content:
        raise HTTPException(422, "Empty file")
    types, magic_ok = ALLOWED[ext]
    if file.content_type not in types or not magic_ok(content[:8]):
        log_event(db, action="document_rejected", actor_type="user", user_id=user.id, outcome="refused",
                  details={"filename": file.filename, "reason": "content does not match extension"})
        raise HTTPException(415, "File content does not match its type")
    if draft_id:
        d = db.get(ApplicationDraft, draft_id)
        if d is None or d.user_id != user.id:
            raise HTTPException(404, "Draft not found")
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", Path(file.filename).name)[:120]
    folder = Path(s.upload_dir) / str(user.id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}{ext}"
    path.write_bytes(content)
    doc = Document(user_id=user.id, draft_id=draft_id, doc_type=doc_type, filename=safe,
                   content_type=file.content_type, size_bytes=len(content), storage_path=str(path))
    db.add(doc)
    db.commit()
    log_event(db, action="document_uploaded", actor_type="user", user_id=user.id, entity_type="document",
              entity_id=doc.id, details={"filename": safe, "size": len(content)})
    return doc


@router.get("", response_model=list[DocumentOut])
def list_documents(user: User = CurrentUser, db: Session = Depends(get_db)):
    return db.scalars(select(Document).where(Document.user_id == user.id)
                      .order_by(Document.created_at.desc())).all()


@router.get("/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: uuid.UUID, user: User = CurrentUser, db: Session = Depends(get_db)):
    return _own(db, user, doc_id)


@router.delete("/{doc_id}", status_code=204)
def delete_document(doc_id: uuid.UUID, user: User = CurrentUser, db: Session = Depends(get_db)):
    doc = _own(db, user, doc_id)
    Path(doc.storage_path).unlink(missing_ok=True)
    db.delete(doc)
    db.commit()
    log_event(db, action="document_deleted", actor_type="user", user_id=user.id, entity_type="document",
              entity_id=doc_id)


@router.post("/{doc_id}/process")
def process(doc_id: uuid.UUID, user: User = CurrentUser, db: Session = Depends(get_db)):
    """Extracts text (OCR for images and scans) and proposes values for the draft's own fields."""
    return process_document(db, _own(db, user, doc_id))
