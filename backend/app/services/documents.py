import re
from pathlib import Path

from sqlalchemy.orm import Session

from app.models import ApplicationDraft, Document, GovernmentService
from app.services.audit import log_event
from app.services.fields import validate_field


def ocr_available() -> bool:
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def extract_text(path: str, content_type: str) -> tuple[str, str | None]:
    """Returns (text, note). Empty text with a note means the file could not be read."""
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".pdf":
        import pymupdf
        with pymupdf.open(p) as pdf:
            text = "\n".join(page.get_text() for page in pdf).strip()
        if text:
            return text, None
        if not ocr_available():
            return "", "ocr_unavailable"
        import pytesseract
        from PIL import Image
        import io
        with pymupdf.open(p) as pdf:
            imgs = [Image.open(io.BytesIO(pg.get_pixmap(dpi=200).tobytes("png"))) for pg in pdf]
        return "\n".join(pytesseract.image_to_string(i, lang="eng+tel") for i in imgs).strip(), None
    if ext == ".docx":
        import docx
        d = docx.Document(str(p))
        return "\n".join(x.text for x in d.paragraphs if x.text.strip()), None
    if ext in (".png", ".jpg", ".jpeg"):
        if not ocr_available():
            return "", "ocr_unavailable"
        import pytesseract
        from PIL import Image
        return pytesseract.image_to_string(Image.open(p), lang="eng+tel").strip(), None
    return "", "unsupported"


def propose_fields(svc: GovernmentService, text: str) -> dict:
    """Finds 'Label: value' lines that match the service's own field labels. Values must validate.
    Nothing is inferred: a field with no matching labelled line is simply not proposed."""
    out = {}
    lines = [ln.strip() for ln in text.splitlines()]
    for spec in svc.required_fields:
        labels = {spec["label_en"].lower(), spec["label_te"], spec["key"].replace("_", " ")}
        for ln in lines:
            m = re.match(r"^(.{2,80}?)\s*[:：\-]\s*(.+)$", ln)
            if m and m.group(1).strip().lower() in {x.lower() for x in labels}:
                ok, val = validate_field(spec, m.group(2))
                if ok:
                    out[spec["key"]] = val
                    break
    return out


def process_document(db: Session, doc: Document, actor: str = "user", agent: str | None = None) -> dict:
    text, note = extract_text(doc.storage_path, doc.content_type)
    proposals: dict = {}
    if doc.draft_id:
        draft = db.get(ApplicationDraft, doc.draft_id)
        svc = db.get(GovernmentService, draft.service_id)
        proposals = propose_fields(svc, text) if text else {}
    doc.extracted_text = text or None
    doc.extracted_fields = proposals or None
    doc.validation_status = "extracted" if text else "unreadable"
    db.commit()
    log_event(db, action="document_processed", actor_type=actor, agent=agent or "document_processing",
              user_id=doc.user_id, entity_type="document", entity_id=doc.id,
              outcome="success" if text else "error",
              details={"characters": len(text), "proposed_fields": sorted(proposals), "note": note})
    return {"document_id": str(doc.id), "status": doc.validation_status, "characters": len(text),
            "proposed_fields": proposals, "note": note}
