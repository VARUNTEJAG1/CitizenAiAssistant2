import uuid

from sqlalchemy import select

from app.agents.common import choice_index, db_of, load_user, trace
from app.agents.messages import t
from app.core.config import get_settings
from app.models import Application, ApplicationDraft, GovernmentService
from app.rag.service_match import infer_service_code
from app.services import applications as app_svc
from app.services.errors import ServiceError
from app.services.fields import label, validate_field


def ask_text(spec: dict, lang: str) -> str:
    hint = {"date": t("hint_date", lang), "number": t("hint_number", lang)}.get(spec.get("type"), "")
    return t("ask_field", lang, label=label(spec, lang)) + hint


def service_name(svc: GovernmentService, lang: str) -> str:
    return svc.name_te if lang == "te" else svc.name_en


def service_options(db, lang: str) -> tuple[list[str], str]:
    svcs = db.scalars(select(GovernmentService).where(GovernmentService.is_active.is_(True))
                      .order_by(GovernmentService.name_en)).all()
    return [s.code for s in svcs], "\n".join(f"{i}) {service_name(s, lang)}" for i, s in enumerate(svcs, 1))


def reask(db, state) -> str | None:
    """The question the citizen still owes an answer to, used after a side question."""
    if state.get("flow") != "apply" or not state.get("active_service_code"):
        return None
    svc = app_svc.get_service(db, state["active_service_code"])
    key = state.get("awaiting_field")
    spec = next((f for f in svc.required_fields if f["key"] == key), None)
    return ask_text(spec, state["language"]) if spec else None


def advance(db, draft, svc, lang) -> dict:
    miss = app_svc.missing_fields(svc, draft.collected_data)
    if miss:
        return {"reply": ask_text(miss[0], lang), "awaiting_field": miss[0]["key"], "flow": "apply"}
    docs = app_svc.missing_documents(db, draft, svc) if get_settings().require_documents else []
    if docs:
        return {"reply": t("need_documents", lang, list=", ".join(docs)), "awaiting_field": "documents", "flow": "apply"}
    return {"pending_action": {"type": "submit_application", "draft_id": str(draft.id)}, "awaiting_field": None,
            "flow": "apply"}


def application_filling(state, config):
    """Application Filling Agent: one question at a time, every answer validated, review before submit."""
    db, lang = db_of(config), state["language"]
    user = load_user(db, state)
    code, awaiting, text = state.get("active_service_code"), state.get("awaiting_field"), state["input"]
    if awaiting == "__service__":
        idx = choice_index(text, len(state.get("options", [])))
        code = state["options"][idx] if idx is not None else infer_service_code(db, text)
        if code is None:
            return {"reply": t("bad_choice", lang)}
    if not code:
        codes, listing = service_options(db, lang)
        return {"reply": t("choose_service", lang, list=listing), "flow": "apply", "awaiting_field": "__service__",
                "options": codes}
    svc = app_svc.get_service(db, code)
    draft = app_svc.get_or_create_draft(db, user, svc, lang, actor="agent")
    base = {"active_service_code": code, "active_draft_id": str(draft.id), "options": []}
    spec = next((f for f in svc.required_fields if f["key"] == awaiting), None)
    if spec is not None:
        ok, _ = validate_field(spec, text)
        if not ok:
            return {**base, "reply": t("invalid", lang) + ask_text(spec, lang)}
        app_svc.set_fields(db, draft, svc, {spec["key"]: text}, actor="agent", agent="application_filling")
    out = advance(db, draft, svc, lang)
    trace(db, state, "application_filling", "application_step", details={"service": code, "next": out.get("awaiting_field") or "review"})
    return {**base, **out}


def latest_application(db, user, code: str | None = None):
    q = select(Application).where(Application.user_id == user.id)
    if code:
        q = q.join(GovernmentService, GovernmentService.id == Application.service_id).where(GovernmentService.code == code)
    return db.scalar(q.order_by(Application.created_at.desc()).limit(1))
