import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.appointment_sandbox import IST
from app.api.deps import CurrentUser
from app.core.db import get_db
from app.models import Appointment, User
from app.schemas.records import AppointmentOut
from app.services import appointments as svc
from app.services.applications import get_service

router = APIRouter(prefix="/api/appointments", tags=["appointments"])


class BookBody(BaseModel):
    service_code: str
    slot_start: datetime
    application_id: uuid.UUID | None = None


class RescheduleBody(BaseModel):
    slot_start: datetime


def _own(db, user, appt_id) -> Appointment:
    a = db.get(Appointment, appt_id)
    if a is None or a.user_id != user.id:
        raise HTTPException(404, "Appointment not found")
    return a


@router.get("", response_model=list[AppointmentOut])
def my_appointments(user: User = CurrentUser, db: Session = Depends(get_db)):
    return db.scalars(select(Appointment).where(Appointment.user_id == user.id)
                      .order_by(Appointment.slot_start.desc())).all()


@router.get("/slots")
def slots(service_code: str, days: int = Query(14, ge=1, le=30), user: User = CurrentUser,
          db: Session = Depends(get_db)):
    service = get_service(db, service_code)
    return {"integration_mode": "SANDBOX_SIMULATED", "timezone": "Asia/Kolkata",
            "slots": [s.astimezone(IST).isoformat() for s in svc.available_slots(db, service, days)]}


@router.post("", response_model=AppointmentOut, status_code=201)
def book(body: BookBody, user: User = CurrentUser, db: Session = Depends(get_db)):
    return svc.book(db, user, get_service(db, body.service_code), body.slot_start, body.application_id)


@router.post("/{appt_id}/cancel", response_model=AppointmentOut)
def cancel(appt_id: uuid.UUID, user: User = CurrentUser, db: Session = Depends(get_db)):
    return svc.cancel(db, user, _own(db, user, appt_id))


@router.post("/{appt_id}/reschedule", response_model=AppointmentOut)
def reschedule(appt_id: uuid.UUID, body: RescheduleBody, user: User = CurrentUser, db: Session = Depends(get_db)):
    return svc.reschedule(db, user, _own(db, user, appt_id), body.slot_start)
