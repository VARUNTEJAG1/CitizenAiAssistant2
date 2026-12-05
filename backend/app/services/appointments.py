import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters import appointment_sandbox as sandbox
from app.models import Appointment, GovernmentService, User
from app.services.audit import log_event
from app.services.errors import ServiceError
from app.services.notifications import notify


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _booked(db: Session, service_id: uuid.UUID) -> set[datetime]:
    rows = db.scalars(select(Appointment.slot_start).where(Appointment.service_id == service_id,
                                                           Appointment.status == "booked")).all()
    return {r.astimezone(sandbox.IST) for r in rows}


def available_slots(db: Session, svc: GovernmentService, days: int = 14) -> list[datetime]:
    return sandbox.list_available(_now(), _booked(db, svc.id), days)


def book(db: Session, user: User, svc: GovernmentService, slot: datetime, application_id=None,
         channels=("web",), actor="user", agent=None) -> Appointment:
    slot = slot.astimezone(sandbox.IST)
    resp = sandbox.reserve(_now(), slot, _booked(db, svc.id))
    if not resp["ok"]:
        log_event(db, action="appointment_booking_failed", actor_type=actor, agent=agent, user_id=user.id,
                  outcome="error", details=resp)
        raise ServiceError(f"Booking failed: {resp['reason']}", "booking_failed", 409)
    appt = Appointment(user_id=user.id, service_id=svc.id, application_id=application_id, slot_start=slot,
                       slot_end=slot + timedelta(hours=1), location=resp["location"], status="booked",
                       booking_reference=resp["booking_reference"], integration_mode=resp["integration_mode"])
    db.add(appt)
    db.commit()
    log_event(db, action="appointment_booked", actor_type=actor, agent=agent, user_id=user.id,
              entity_type="appointment", entity_id=appt.id, details={"reference": appt.booking_reference})
    notify(db, user, "Appointment booked", f"{appt.booking_reference} on {slot:%d %b %Y %H:%M} IST (SANDBOX_SIMULATED)", channels)
    return appt


def _changeable(db: Session, user: User, appt: Appointment, action: str, actor: str, agent):
    if appt.user_id != user.id:
        raise ServiceError("Appointment not found", "not_found", 404)
    reason = None
    if appt.status != "booked":
        reason = "only booked appointments can be changed"
    elif appt.slot_start - _now() < timedelta(hours=sandbox.CHANGE_CUTOFF_HOURS):
        reason = f"changes are not allowed within {sandbox.CHANGE_CUTOFF_HOURS} hours of the slot"
    if reason:
        log_event(db, action=f"appointment_{action}_refused", actor_type=actor, agent=agent or "safety",
                  user_id=user.id, entity_type="appointment", entity_id=appt.id, outcome="refused",
                  details={"reason": reason})
        raise ServiceError(f"Cannot {action}: {reason}", "not_allowed", 409)


def cancel(db: Session, user: User, appt: Appointment, channels=("web",), actor="user", agent=None) -> Appointment:
    _changeable(db, user, appt, "cancel", actor, agent)
    appt.status = "cancelled"
    db.commit()
    log_event(db, action="appointment_cancelled", actor_type=actor, agent=agent, user_id=user.id,
              entity_type="appointment", entity_id=appt.id)
    notify(db, user, "Appointment cancelled", f"{appt.booking_reference} is cancelled", channels)
    return appt


def reschedule(db: Session, user: User, appt: Appointment, new_slot: datetime, channels=("web",),
               actor="user", agent=None) -> Appointment:
    _changeable(db, user, appt, "reschedule", actor, agent)
    new_slot = new_slot.astimezone(sandbox.IST)
    booked = _booked(db, appt.service_id) - {appt.slot_start.astimezone(sandbox.IST)}
    resp = sandbox.reserve(_now(), new_slot, booked)
    if not resp["ok"]:
        log_event(db, action="appointment_reschedule_failed", actor_type=actor, agent=agent, user_id=user.id,
                  entity_type="appointment", entity_id=appt.id, outcome="error", details=resp)
        raise ServiceError(f"Reschedule failed: {resp['reason']}", "booking_failed", 409)
    old = appt.slot_start
    appt.slot_start, appt.slot_end = new_slot, new_slot + timedelta(hours=1)
    db.commit()
    log_event(db, action="appointment_rescheduled", actor_type=actor, agent=agent, user_id=user.id,
              entity_type="appointment", entity_id=appt.id, details={"from": old.isoformat(), "to": new_slot.isoformat()})
    notify(db, user, "Appointment rescheduled", f"{appt.booking_reference} moved to {new_slot:%d %b %Y %H:%M} IST", channels)
    return appt
