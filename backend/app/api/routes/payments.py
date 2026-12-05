import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.db import get_db
from app.models import Application, Payment, User
from app.schemas.records import PaymentOut
from app.services import payments as svc

router = APIRouter(prefix="/api/payments", tags=["payments"])


class InitiateBody(BaseModel):
    application_id: uuid.UUID
    quote_token: str


class CheckoutBody(BaseModel):
    outcome: Literal["success", "failure"] = "success"


class VerifyBody(BaseModel):
    gateway_payment_id: str | None = None
    signature: str | None = None


def _app(db, user, app_id) -> Application:
    a = db.get(Application, app_id)
    if a is None or a.user_id != user.id:
        raise HTTPException(404, "Application not found")
    return a


def _pay(db, user, pay_id) -> Payment:
    p = db.get(Payment, pay_id)
    if p is None or p.user_id != user.id:
        raise HTTPException(404, "Payment not found")
    return p


@router.get("", response_model=list[PaymentOut])
def my_payments(user: User = CurrentUser, db: Session = Depends(get_db)):
    return db.scalars(select(Payment).where(Payment.user_id == user.id).order_by(Payment.created_at.desc())).all()


@router.get("/quote")
def quote(application_id: uuid.UUID, user: User = CurrentUser, db: Session = Depends(get_db)):
    return svc.quote(db, user, _app(db, user, application_id))


@router.post("", response_model=PaymentOut, status_code=201)
def initiate(body: InitiateBody, user: User = CurrentUser, db: Session = Depends(get_db)):
    return svc.initiate(db, user, _app(db, user, body.application_id), body.quote_token)


@router.post("/{pay_id}/sandbox-checkout")
def checkout(pay_id: uuid.UUID, body: CheckoutBody, user: User = CurrentUser, db: Session = Depends(get_db)):
    """SANDBOX_SIMULATED: stands in for the gateway checkout page and returns the signed callback."""
    return svc.sandbox_checkout(db, user, _pay(db, user, pay_id), body.outcome)


@router.post("/{pay_id}/verify", response_model=PaymentOut)
def verify(pay_id: uuid.UUID, body: VerifyBody, user: User = CurrentUser, db: Session = Depends(get_db)):
    return svc.verify(db, user, _pay(db, user, pay_id), body.gateway_payment_id, body.signature)


@router.get("/{pay_id}/receipt")
def receipt(pay_id: uuid.UUID, user: User = CurrentUser, db: Session = Depends(get_db)):
    return svc.receipt(db, user, _pay(db, user, pay_id))
