"""SANDBOX_SIMULATED appointment calendar. Slots are generated: weekdays, hourly 10:00 to 15:00 IST,
for the next 14 days. A slot is free unless it is already booked in our database."""
import secrets
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

INTEGRATION_MODE = "SANDBOX_SIMULATED"
IST = ZoneInfo("Asia/Kolkata")
HOURS = (10, 11, 12, 13, 14, 15)
CHANGE_CUTOFF_HOURS = 2  # sandbox policy: no cancel or reschedule within 2 hours of the slot
LOCATION = "Sandbox Citizen Service Center"


def all_slots(now: datetime, days: int = 14) -> list[datetime]:
    now_ist = now.astimezone(IST)
    out = []
    for d in range(1, days + 1):
        day = (now_ist + timedelta(days=d)).date()
        if day.weekday() >= 5:
            continue
        out += [datetime(day.year, day.month, day.day, h, tzinfo=IST) for h in HOURS]
    return out


def list_available(now: datetime, booked: set[datetime], days: int = 14) -> list[datetime]:
    return [s for s in all_slots(now, days) if s not in booked]


def reserve(now: datetime, slot: datetime, booked: set[datetime]) -> dict:
    if slot not in all_slots(now):
        return {"ok": False, "integration_mode": INTEGRATION_MODE, "reason": "not an offered slot"}
    if slot in booked:
        return {"ok": False, "integration_mode": INTEGRATION_MODE, "reason": "slot already taken"}
    return {"ok": True, "integration_mode": INTEGRATION_MODE, "location": LOCATION,
            "booking_reference": f"APT-{secrets.token_hex(3).upper()}"}
