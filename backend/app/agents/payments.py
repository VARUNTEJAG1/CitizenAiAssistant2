import uuid

from app.agents.application import latest_application, service_name
from app.agents.common import db_of, load_user, trace
from app.agents.messages import t
from app.models import GovernmentService
from app.services import payments as pay_svc
from app.services.applications import find_own_application
from app.services.errors import ServiceError

_KNOWN = {"no_fee": "no_fee", "already_paid": "already_paid"}


def payment_agent(state, config):
    """Payment Agent, step 1: pick the application and show the official fee. Nothing is charged yet."""
    db, lang = db_of(config), state["language"]
    user = load_user(db, state)
    ref = state.get("tool_results", {}).get("reference")
    app = find_own_application(db, user, ref) if ref else latest_application(db, user, state.get("active_service_code"))
    if app is None:
        return {"reply": t("no_application", lang)}
    try:
        q = pay_svc.quote(db, user, app)
    except ServiceError as e:
        key = _KNOWN.get(e.code)
        return {"reply": t(key, lang) if key else e.message}
    return {"pending_action": {"type": "pay", "application_id": str(app.id), "quote_token": q["quote_token"]}}


def payment_execute(state, config):
    """Payment Agent, step 2: runs only after the citizen's YES. Success needs a verified gateway signature."""
    db, lang = db_of(config), state["language"]
    user = load_user(db, state)
    act = state["confirmed_action"]
    from app.models import Application
    app = db.get(Application, uuid.UUID(act["application_id"]))
    try:
        pay = pay_svc.initiate(db, user, app, act["quote_token"], actor="agent", agent="payment")
        cb = pay_svc.sandbox_checkout(db, user, pay, "success")  # SANDBOX_SIMULATED gateway checkout
        pay = pay_svc.verify(db, user, pay, cb.get("payment_id"), cb.get("signature"), actor="agent", agent="payment", channels=())
    except ServiceError as e:
        trace(db, state, "payment", "payment_refused", "refused", {"reason": e.code})
        return {"reply": t("pay_failed", lang, reason=e.message)}
    if pay.status != "success":
        return {"reply": t("pay_failed", lang, reason="gateway verification failed")}
    return {"reply": t("paid", lang, receipt=pay.receipt_number, amount=pay.amount, currency=pay.currency),
            "claims": ["payment"], "verified": [f"payment:{pay.receipt_number}"],
            "notify": [{"title": "Payment received", "body": f"Receipt {pay.receipt_number}, {pay.amount} {pay.currency} (test mode)"}]}
