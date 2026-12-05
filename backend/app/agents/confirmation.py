import uuid

from langgraph.types import interrupt

from app.agents.application import service_name
from app.agents.appointments import when_text
from app.agents.common import db_of, load_user, sanitize, trace, yes_no
from app.agents.messages import t
from app.models import Appointment, Application, ApplicationDraft, GovernmentService
from datetime import datetime
from app.services import applications as app_svc
from app.services import payments as pay_svc
from app.services.errors import ServiceError


def _prompt(db, user, act: dict, lang: str) -> tuple[str, dict]:
    """Builds the confirmation text from current database state. Returns (text, extra data to bind to YES)."""
    kind = act["type"]
    if kind == "submit_application":
        draft = db.get(ApplicationDraft, uuid.UUID(act["draft_id"]))
        svc = db.get(GovernmentService, draft.service_id)
        rv = app_svc.review_draft(db, draft, svc, actor="agent", agent="application_filling")
        lines = [f"- {f['label_te'] if lang == 'te' else f['label_en']}: {f['value']}" for f in rv["fields"]]
        text = t("review_header", lang, service=service_name(svc, lang)) + "\n" + "\n".join(lines)
        if rv["missing_documents"]:
            text += "\n" + t("docs_reminder", lang, list=", ".join(rv["missing_documents"]))
        if svc.verification_status != "verified":
            text += "\n(Sample service data, not yet verified by an administrator.)"
        return text + "\n\n" + t("confirm_submit", lang), {"review_hash": rv["review_hash"]}
    if kind == "book_appointment":
        svc = app_svc.get_service(db, act["service_code"])
        return t("confirm_book", lang, service=service_name(svc, lang), when=when_text(datetime.fromisoformat(act["slot"]))), {}
    if kind == "reschedule_appointment":
        a = db.get(Appointment, uuid.UUID(act["appointment_id"]))
        return t("confirm_resched", lang, ref=a.booking_reference, when=when_text(datetime.fromisoformat(act["slot"]))), {}
    if kind == "cancel_appointment":
        a = db.get(Appointment, uuid.UUID(act["appointment_id"]))
        return t("confirm_cancel", lang, ref=a.booking_reference, when=when_text(a.slot_start)), {}
    if kind == "pay":
        app = db.get(Application, uuid.UUID(act["application_id"]))
        q = pay_svc.quote(db, user, app)
        svc = db.get(GovernmentService, app.service_id)
        return t("confirm_pay", lang, service=service_name(svc, lang), ref=app.reference_number, amount=q["amount"], currency=q["currency"]), {}
    if kind == "apply_extracted":
        svc = db.get(GovernmentService, db.get(ApplicationDraft, uuid.UUID(act["draft_id"])).service_id)
        labels = {f["key"]: (f["label_te"] if lang == "te" else f["label_en"]) for f in svc.required_fields}
        fields = ", ".join(f"{labels[k]}: {v}" for k, v in act["fields"].items())
        return t("doc_found", lang, name=act.get("name", ""), fields=fields), {}
    raise ValueError(kind)


def human_confirmation(state, config):
    """The human-in-the-loop checkpoint. The graph pauses here and only continues on an explicit YES."""
    db, lang = db_of(config), state["language"]
    user = load_user(db, state)
    act = state["pending_action"]
    try:
        text, extra = _prompt(db, user, act, lang)
    except ServiceError as e:
        return {"reply": e.message, "pending_action": None}
    answer = interrupt({"message": text, "action": act["type"]})
    decision = yes_no(answer)
    while decision is None:
        answer = interrupt({"message": t("reconfirm", lang) + text, "action": act["type"]})
        decision = yes_no(answer)
    clean, _ = sanitize(answer)
    update = {"messages": [{"role": "user", "content": clean}]}
    if decision == "yes":
        trace(db, state, "safety", "citizen_confirmed", details={"action": act["type"]})
        return {**update, "confirmed_action": {**act, **extra}}
    trace(db, state, "safety", "citizen_declined", details={"action": act["type"]})
    keep = act["type"] == "apply_extracted"
    return {**update, "reply": t("declined", lang), "pending_action": None, "confirmed_action": None,
            "flow": "apply" if keep else None, "awaiting_field": state.get("awaiting_field") if keep else None}


def application_submit(state, config):
    """Application Filling Agent, final step: confirm the reviewed hash, submit, and report only what the portal returned."""
    db, lang = db_of(config), state["language"]
    user = load_user(db, state)
    act = state["confirmed_action"]
    reset = {"flow": None, "awaiting_field": None, "active_service_code": None, "active_draft_id": None, "options": []}
    draft = db.get(ApplicationDraft, uuid.UUID(act["draft_id"]))
    if draft is None or draft.user_id != user.id:
        return {"reply": t("unverified", lang), **reset}
    svc = db.get(GovernmentService, draft.service_id)
    try:
        app_svc.confirm_draft(db, draft, svc, act["review_hash"], actor="agent", agent="application_filling")
        app = app_svc.submit_confirmed_draft(db, draft, svc, user, channels=(), actor="agent", agent="application_filling")
    except ServiceError as e:
        return {"reply": t("submit_failed", lang, reason=e.message), **{**reset, "flow": "apply"}}
    return {"reply": t("submitted", lang, ref=app.reference_number), "claims": ["submission"],
            "verified": [f"submission:{app.reference_number}"], **reset,
            "notify": [{"title": "Application submitted", "body": f"Reference {app.reference_number} (SANDBOX_SIMULATED)"}]}
