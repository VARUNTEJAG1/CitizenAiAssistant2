from datetime import datetime

from sqlalchemy import select

from app.adapters.appointment_sandbox import IST
from app.agents.application import latest_application, service_options
from app.agents.common import choice_index, db_of, load_user, trace
from app.agents.messages import t
from app.models import Appointment, GovernmentService
from app.services import appointments as appt_svc
from app.services.applications import get_service
from app.services.errors import ServiceError


def when_text(dt: datetime) -> str:
    return dt.astimezone(IST).strftime("%a %d %b %Y, %I:%M %p")


def _latest_booked(db, user):
    return db.scalar(select(Appointment).where(Appointment.user_id == user.id, Appointment.status == "booked")
                     .order_by(Appointment.slot_start).limit(1))


def _offer_slots(db, svc, lang, flow, target=None):
    slots = appt_svc.available_slots(db, svc)[:6]
    if not slots:
        return {"reply": t("no_slots", lang), "flow": None, "awaiting_field": None}
    listing = "\n".join(f"{i}) {when_text(s)}" for i, s in enumerate(slots, 1))
    name = svc.name_te if lang == "te" else svc.name_en
    return {"reply": t("slots", lang, service=name, list=listing), "flow": flow, "awaiting_field": "__slot__",
            "options": [s.isoformat() for s in slots], "active_service_code": svc.code, "target_id": target}


def appointment_booking(state, config):
    """Appointment Booking Agent: shows real availability, then hands the chosen slot to confirmation."""
    db, lang, intent, text = db_of(config), state["language"], state["intent"], state["input"]
    user = load_user(db, state)
    if intent == "cancel_appt":
        appt = _latest_booked(db, user)
        if appt is None:
            return {"reply": t("no_appointment", lang)}
        return {"pending_action": {"type": "cancel_appointment", "appointment_id": str(appt.id)}}
    if intent == "reschedule":
        appt = _latest_booked(db, user)
        if appt is None:
            return {"reply": t("no_appointment", lang)}
        svc = db.get(GovernmentService, appt.service_id)
        return _offer_slots(db, svc, lang, "reschedule", str(appt.id))
    awaiting, flow = state.get("awaiting_field"), state.get("flow")
    if intent == "appointment" and awaiting == "__slot__":
        idx = choice_index(text, len(state.get("options", [])))
        if idx is None:
            return {"reply": t("bad_choice", lang)}
        slot = state["options"][idx]
        common = {"awaiting_field": None, "flow": None, "options": []}
        if flow == "reschedule":
            return {**common, "pending_action": {"type": "reschedule_appointment", "appointment_id": state["target_id"], "slot": slot}}
        return {**common, "pending_action": {"type": "book_appointment", "service_code": state["active_service_code"], "slot": slot}}
    code = state.get("active_service_code")
    if awaiting == "__service__":
        idx = choice_index(text, len(state.get("options", [])))
        code = state["options"][idx] if idx is not None else None
        if code is None:
            return {"reply": t("bad_choice", lang)}
    if not code:
        last = latest_application(db, user)
        code = db.get(GovernmentService, last.service_id).code if last else None
    if not code:
        codes, listing = service_options(db, lang)
        return {"reply": t("choose_service", lang, list=listing), "flow": "book", "awaiting_field": "__service__", "options": codes}
    return _offer_slots(db, get_service(db, code), lang, "book")


def execute_appointment(state, config):
    db, lang = db_of(config), state["language"]
    user = load_user(db, state)
    act = state["confirmed_action"]
    channels = tuple(state.get("notify_channels", ())) or ()
    try:
        if act["type"] == "book_appointment":
            svc = get_service(db, act["service_code"])
            app = latest_application(db, user, svc.code)
            a = appt_svc.book(db, user, svc, datetime.fromisoformat(act["slot"]), app.id if app else None,
                              channels=(), actor="agent", agent="appointment_booking")
            reply = t("booked", lang, ref=a.booking_reference, when=when_text(a.slot_start))
            return {"reply": reply, "claims": ["booking"], "verified": [f"booking:{a.booking_reference}"],
                    "notify": [{"title": "Appointment booked", "body": f"{a.booking_reference}, {when_text(a.slot_start)} (SANDBOX_SIMULATED)"}]}
        appt = db.get(Appointment, __import__("uuid").UUID(act["appointment_id"]))
        if appt is None or appt.user_id != user.id:
            raise ServiceError("Appointment not found", "not_found", 404)
        if act["type"] == "cancel_appointment":
            appt_svc.cancel(db, user, appt, channels=(), actor="agent", agent="appointment_booking")
            return {"reply": t("appt_cancelled", lang, ref=appt.booking_reference), "claims": ["cancellation"],
                    "verified": [f"cancellation:{appt.booking_reference}"],
                    "notify": [{"title": "Appointment cancelled", "body": appt.booking_reference}]}
        appt_svc.reschedule(db, user, appt, datetime.fromisoformat(act["slot"]), channels=(), actor="agent",
                            agent="appointment_booking")
        return {"reply": t("appt_moved", lang, ref=appt.booking_reference, when=when_text(appt.slot_start)),
                "claims": ["reschedule"], "verified": [f"reschedule:{appt.booking_reference}"],
                "notify": [{"title": "Appointment rescheduled", "body": f"{appt.booking_reference}, {when_text(appt.slot_start)}"}]}
    except ServiceError as e:
        trace(db, state, "appointment_booking", "appointment_action_failed", "error", {"reason": e.message})
        return {"reply": t("booking_failed", lang, reason=e.message)}
