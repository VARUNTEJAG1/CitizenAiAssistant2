import uuid

from sqlalchemy import select

from app.agents.application import advance
from app.agents.common import db_of, load_user, trace
from app.agents.messages import t
from app.models import ApplicationDraft, Document, GovernmentService
from app.services import applications as app_svc
from app.services.documents import process_document


def document_processing(state, config):
    """Document Processing Agent: reads the latest upload and offers extracted values for confirmation."""
    db, lang = db_of(config), state["language"]
    user = load_user(db, state)
    q = select(Document).where(Document.user_id == user.id)
    if state.get("active_draft_id"):
        q = q.where(Document.draft_id == uuid.UUID(state["active_draft_id"]))
    doc = db.scalar(q.order_by(Document.created_at.desc()).limit(1))
    if doc is None:
        return {"reply": t("doc_none", lang)}
    out = process_document(db, doc, actor="agent", agent="document_processing")
    draft = db.get(ApplicationDraft, doc.draft_id) if doc.draft_id else None
    svc = db.get(GovernmentService, draft.service_id) if draft else None
    wanted = {k: v for k, v in out["proposed_fields"].items()
              if svc and draft and not str(draft.collected_data.get(k, "")).strip()}
    if wanted:
        return {"pending_action": {"type": "apply_extracted", "doc_id": str(doc.id), "draft_id": str(draft.id), "fields": wanted, "name": doc.filename},
                "active_service_code": svc.code, "active_draft_id": str(draft.id)}
    note = t("doc_ocr", lang) if out["note"] == "ocr_unavailable" else ""
    return {"reply": t("doc_nothing", lang, name=doc.filename, note=note).strip()}


def document_apply(state, config):
    db, lang = db_of(config), state["language"]
    user = load_user(db, state)
    act = state["confirmed_action"]
    draft = db.get(ApplicationDraft, uuid.UUID(act["draft_id"]))
    if draft is None or draft.user_id != user.id:
        return {"reply": t("unverified", lang)}
    svc = db.get(GovernmentService, draft.service_id)
    app_svc.set_fields(db, draft, svc, act["fields"], actor="agent", agent="document_processing")
    labels = {f["key"]: (f["label_te"] if lang == "te" else f["label_en"]) for f in svc.required_fields}
    done = ", ".join(f"{labels[k]}: {v}" for k, v in act["fields"].items())
    nxt = advance(db, draft, svc, lang)
    text = t("doc_applied", lang, fields=done) + ("\n" + nxt["reply"] if nxt.get("reply") else "")
    out = {"reply": text, "flow": "apply", "awaiting_field": nxt.get("awaiting_field"), "active_service_code": svc.code,
           "active_draft_id": str(draft.id)}
    if nxt.get("pending_action"):  # everything is complete: go on to the review checkpoint
        out["pending_action"], out["reply"] = nxt["pending_action"], t("doc_applied", lang, fields=done)
    return out
