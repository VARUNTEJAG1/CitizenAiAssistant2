import hashlib
import secrets
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters import payment_gateway_sandbox as gw
from app.models import Application, GovernmentService, Payment, User
from app.services.audit import log_event
from app.services.errors import ServiceError
from app.services.notifications import notify


def quote(db: Session, user: User, app: Application) -> dict:
    if app.user_id != user.id:
        raise ServiceError("Application not found", "not_found", 404)
    svc = db.get(GovernmentService, app.service_id)
    if svc.fee_amount <= 0:
        raise ServiceError("No fee is due for this service.", "no_fee", 409)
    paid = db.scalar(select(Payment).where(Payment.application_id == app.id, Payment.status == "success"))
    if paid:
        raise ServiceError("This application is already paid.", "already_paid", 409)
    token = hashlib.sha256(f"{app.id}:{svc.fee_amount}:{svc.fee_currency}".encode()).hexdigest()
    return {"application_id": str(app.id), "reference_number": app.reference_number, "service": svc.code,
            "amount": str(svc.fee_amount), "currency": svc.fee_currency, "quote_token": token,
            "verification_status": svc.verification_status}


def initiate(db: Session, user: User, app: Application, quote_token: str, actor="user", agent=None) -> Payment:
    """Creates the payment only with the quote_token the citizen was shown, which is the confirmation."""
    q = quote(db, user, app)
    if quote_token != q["quote_token"]:
        log_event(db, action="payment_refused", actor_type=actor, agent=agent or "safety", user_id=user.id,
                  entity_type="application", entity_id=app.id, outcome="refused", details={"reason": "stale_quote"})
        raise ServiceError("The fee changed or the quote is invalid. Please review the fee again.", "stale_quote")
    if db.scalar(select(Payment).where(Payment.application_id == app.id, Payment.status == "pending")):
        raise ServiceError("A payment for this application is already in progress.", "in_progress")
    amount = Decimal(q["amount"])
    order = gw.create_order(int(amount * 100), q["currency"], app.reference_number or str(app.id))
    pay = Payment(user_id=user.id, application_id=app.id, amount=amount, currency=q["currency"], status="pending",
                  gateway="razorpay_test_sandbox", gateway_order_id=order["order_id"],
                  user_confirmed_at=datetime.now(timezone.utc), integration_mode=order["integration_mode"])
    db.add(pay)
    db.commit()
    log_event(db, action="payment_initiated", actor_type=actor, agent=agent, user_id=user.id,
              entity_type="payment", entity_id=pay.id, details={"amount": q["amount"], "order": order["order_id"]})
    return pay


def sandbox_checkout(db: Session, user: User, pay: Payment, outcome: str) -> dict:
    if pay.user_id != user.id:
        raise ServiceError("Payment not found", "not_found", 404)
    if pay.status != "pending":
        raise ServiceError("This payment is not pending.", "not_pending")
    return gw.checkout(pay.gateway_order_id, outcome)


def verify(db: Session, user: User, pay: Payment, payment_id: str | None, signature: str | None,
           actor="user", agent=None, channels=("web",)) -> Payment:
    """Success is recorded only when the gateway signature checks out. Anything else is failed."""
    if pay.user_id != user.id:
        raise ServiceError("Payment not found", "not_found", 404)
    if pay.status != "pending":
        raise ServiceError("This payment is not pending.", "not_pending")
    ok = bool(payment_id and signature and gw.verify_signature(pay.gateway_order_id, payment_id, signature))
    if ok:
        pay.status, pay.gateway_payment_id = "success", payment_id
        pay.paid_at = datetime.now(timezone.utc)
        pay.receipt_number = f"RCPT-{pay.paid_at:%Y%m%d}-{secrets.token_hex(3).upper()}"
    else:
        pay.status = "failed"
    db.commit()
    log_event(db, action="payment_verified" if ok else "payment_failed", actor_type=actor, agent=agent,
              user_id=user.id, entity_type="payment", entity_id=pay.id, outcome="success" if ok else "error",
              details={"receipt": pay.receipt_number})
    if ok:
        notify(db, user, "Payment received", f"Receipt {pay.receipt_number}, {pay.amount} {pay.currency} (test mode)", channels)
    return pay


def receipt(db: Session, user: User, pay: Payment) -> dict:
    if pay.user_id != user.id:
        raise ServiceError("Payment not found", "not_found", 404)
    if pay.status != "success":
        raise ServiceError("Receipts exist only for successful payments.", "no_receipt")
    app = db.get(Application, pay.application_id) if pay.application_id else None
    return {"receipt_number": pay.receipt_number, "amount": str(pay.amount), "currency": pay.currency,
            "paid_at": pay.paid_at.isoformat(), "gateway": pay.gateway, "gateway_payment_id": pay.gateway_payment_id,
            "application_reference": app.reference_number if app else None,
            "integration_mode": pay.integration_mode,
            "notice": "Test-mode payment. No real money moved." if pay.integration_mode != "REAL" else None}
