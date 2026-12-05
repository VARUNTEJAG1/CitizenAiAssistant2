import hashlib
import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters import gov_portal_sandbox
from app.core.config import get_settings
from app.models import Application, ApplicationDraft, ApplicationEvent, Document, GovernmentService, User
from app.services.audit import log_event
from app.services.errors import ServiceError
from app.services.fields import validate_field
from app.services.notifications import notify

ACTIVE = ("collecting", "awaiting_confirmation", "confirmed")


def get_service(db: Session, code: str) -> GovernmentService:
    svc = db.scalar(select(GovernmentService).where(GovernmentService.code == code,
                                                    GovernmentService.is_active.is_(True)))
    if svc is None:
        raise ServiceError("Service not found", "not_found", 404)
    return svc


def get_or_create_draft(db: Session, user: User, svc: GovernmentService, language: str = "en",
                        actor: str = "user") -> ApplicationDraft:
    draft = db.scalar(select(ApplicationDraft).where(
        ApplicationDraft.user_id == user.id, ApplicationDraft.service_id == svc.id,
        ApplicationDraft.status.in_(ACTIVE)))
    if draft is None:
        draft = ApplicationDraft(user_id=user.id, service_id=svc.id, language=language, collected_data={})
        db.add(draft)
        db.commit()
        log_event(db, action="draft_created", actor_type=actor, user_id=user.id, entity_type="draft",
                  entity_id=draft.id, details={"service": svc.code})
    return draft


def missing_fields(svc: GovernmentService, data: dict) -> list[dict]:
    return [f for f in svc.required_fields if f.get("required", True) and not str(data.get(f["key"], "")).strip()]


def _norm(s: str) -> str:
    return " ".join(s.casefold().split())


def missing_documents(db: Session, draft: ApplicationDraft, svc: GovernmentService) -> list[str]:
    docs = db.scalars(select(Document).where(Document.draft_id == draft.id)).all()
    have = {_norm(d.doc_type or "") for d in docs if d.validation_status not in ("rejected", "unreadable")}
    return [r for r in svc.required_documents if _norm(r) not in have]


def set_fields(db: Session, draft: ApplicationDraft, svc: GovernmentService, answers: dict, actor: str = "user",
               agent: str | None = None) -> None:
    """Validates every answer against the service's field spec before storing. Unknown keys are refused."""
    specs = {f["key"]: f for f in svc.required_fields}
    unknown = set(answers) - set(specs)
    if unknown:
        raise ServiceError(f"Unknown fields for this service: {sorted(unknown)}", "unknown_field", 422)
    clean = {}
    for k, v in answers.items():
        ok, val = validate_field(specs[k], str(v))
        if not ok:
            raise ServiceError(f"Invalid value for {k}", "invalid_value", 422)
        clean[k] = val
    draft.collected_data = {**draft.collected_data, **clean}
    draft.status, draft.review_hash, draft.confirmed_at = "collecting", None, None  # any edit voids a review
    db.commit()
    log_event(db, action="draft_updated", actor_type=actor, agent=agent, user_id=draft.user_id,
              entity_type="draft", entity_id=draft.id, details={"fields": sorted(clean)})


def compute_hash(svc: GovernmentService, data: dict) -> str:
    blob = json.dumps({"service": svc.code, "data": data}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def review_draft(db: Session, draft: ApplicationDraft, svc: GovernmentService, actor: str = "user",
                 agent: str | None = None) -> dict:
    """Idempotent. Moves a complete draft to awaiting_confirmation and returns what the citizen must review."""
    if draft.status == "submitted":
        raise ServiceError("This draft was already submitted", "already_submitted")
    miss = [f["key"] for f in missing_fields(svc, draft.collected_data)]
    docs = missing_documents(db, draft, svc) if get_settings().require_documents else []
    if miss or docs:
        raise ServiceError("Draft is incomplete", "incomplete")
    if draft.status in ("collecting", "confirmed") or draft.review_hash != compute_hash(svc, draft.collected_data):
        draft.review_hash = compute_hash(svc, draft.collected_data)
        draft.status = "awaiting_confirmation"
        db.commit()
        log_event(db, action="draft_review_prepared", actor_type=actor, agent=agent, user_id=draft.user_id,
                  entity_type="draft", entity_id=draft.id)
    return {"draft_id": str(draft.id), "review_hash": draft.review_hash, "service": svc.code,
            "fields": [{"key": f["key"], "label_en": f["label_en"], "label_te": f["label_te"],
                        "value": draft.collected_data[f["key"]]} for f in svc.required_fields],
            "missing_documents": missing_documents(db, draft, svc),
            "fee_amount": str(svc.fee_amount), "fee_currency": svc.fee_currency,
            "verification_status": svc.verification_status}


def confirm_draft(db: Session, draft: ApplicationDraft, svc: GovernmentService, review_hash: str,
                  actor: str = "user", agent: str | None = None) -> None:
    """The explicit-confirmation gate. The hash ties the YES to exactly the data that was reviewed."""
    def refuse(reason: str):
        log_event(db, action="submission_refused", actor_type=actor, agent=agent or "safety", user_id=draft.user_id,
                  entity_type="draft", entity_id=draft.id, outcome="refused", details={"reason": reason})
        raise ServiceError("This application cannot be submitted without your confirmation of the current "
                           "review. Please review it again.", reason)
    if draft.status != "awaiting_confirmation" or not draft.review_hash:
        refuse("not_reviewed")
    if review_hash != draft.review_hash or compute_hash(svc, draft.collected_data) != draft.review_hash:
        refuse("review_out_of_date")
    draft.status, draft.confirmed_at = "confirmed", datetime.now(timezone.utc)
    db.commit()
    log_event(db, action="draft_confirmed", actor_type=actor, agent=agent, user_id=draft.user_id,
              entity_type="draft", entity_id=draft.id)


def submit_confirmed_draft(db: Session, draft: ApplicationDraft, svc: GovernmentService, user: User,
                           channels: tuple[str, ...] = ("web",), actor: str = "user",
                           agent: str | None = None) -> Application:
    """Calls the portal only for a confirmed draft, and records success only if the portal confirmed it."""
    if draft.status != "confirmed" or draft.confirmed_at is None or compute_hash(svc, draft.collected_data) != draft.review_hash:
        log_event(db, action="submission_refused", actor_type=actor, agent=agent or "safety", user_id=user.id,
                  entity_type="draft", entity_id=draft.id, outcome="refused", details={"reason": "not_confirmed"})
        raise ServiceError("Submission needs your explicit confirmation first.", "not_confirmed")
    resp = gov_portal_sandbox.submit_application(svc.code, [f["key"] for f in svc.required_fields if f.get("required", True)],
                                                 draft.collected_data)
    if not resp["ok"]:
        log_event(db, action="submission_failed", actor_type=actor, agent=agent, user_id=user.id,
                  entity_type="draft", entity_id=draft.id, outcome="error", details=resp)
        raise ServiceError(resp.get("reason", "portal rejected the submission"), "portal_error", 502)
    app = Application(reference_number=resp["reference_number"], user_id=user.id, service_id=svc.id, status="submitted",
                      data=draft.collected_data, integration_mode=resp["integration_mode"],
                      submitted_at=datetime.now(timezone.utc))
    db.add(app)
    db.flush()
    db.add(ApplicationEvent(application_id=app.id, status="submitted", note="Submitted via sandbox portal"))
    draft.status, draft.application_id = "submitted", app.id
    db.query(Document).filter(Document.draft_id == draft.id).update({"application_id": app.id})
    db.commit()
    log_event(db, action="application_submitted", actor_type=actor, agent=agent, user_id=user.id,
              entity_type="application", entity_id=app.id,
              details={"reference": app.reference_number, "integration_mode": app.integration_mode})
    notify(db, user, "Application submitted", f"Reference {app.reference_number} (SANDBOX_SIMULATED)", channels)
    return app


def find_own_application(db: Session, user: User, reference: str) -> Application | None:
    app = db.scalar(select(Application).where(Application.reference_number == reference.upper()))
    if app is not None and app.user_id != user.id:
        log_event(db, action="application_access_denied", actor_type="user", agent="safety", user_id=user.id,
                  entity_type="application", entity_id=app.id, outcome="refused")
        return None
    return app


def set_status(db: Session, app: Application, status: str, note: str | None, admin: User) -> Application:
    app.status = status
    db.add(ApplicationEvent(application_id=app.id, status=status, note=note))
    db.commit()
    log_event(db, action="application_status_changed", actor_type="admin", user_id=admin.id,
              entity_type="application", entity_id=app.id, details={"status": status})
    owner = db.get(User, app.user_id)
    notify(db, owner, "Application update", f"{app.reference_number}: {status}" + (f". {note}" if note else ""))
    return app
