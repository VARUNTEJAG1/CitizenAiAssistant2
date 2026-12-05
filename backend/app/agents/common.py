import re
import uuid

from sqlalchemy.orm import Session

from app.models import User
from app.services.audit import log_event

_YES = {"yes", "y", "confirm", "i confirm", "yes i confirm", "yes please", "yes confirm", "yes submit", "yes pay",
        "అవును", "నిర్ధారిస్తున్నాను", "నిర్ధారించు", "అవును నిర్ధారిస్తున్నాను"}
_NO = {"no", "n", "cancel", "stop", "don't", "do not", "no thanks", "కాదు", "వద్దు", "లేదు", "రద్దు", "ఆపు"}


def db_of(config) -> Session:
    return config["configurable"]["db"]


def load_user(db: Session, state) -> User:
    return db.get(User, uuid.UUID(state["user_id"]))


def trace(db: Session, state, agent: str, action: str, outcome: str = "success", details: dict | None = None):
    log_event(db, action=action, actor_type="agent", agent=agent, user_id=uuid.UUID(state["user_id"]),
              entity_type="conversation", entity_id=state.get("conversation_id"), outcome=outcome,
              details={**(details or {}), "intent": state.get("intent"), "channel": state.get("channel")})


def yes_no(text: str) -> str | None:
    """Only an exact, explicit answer counts. Anything ambiguous returns None and is asked again."""
    norm = re.sub(r"[.!,\s]+$", "", " ".join(text.lower().split()))
    if norm in _YES:
        return "yes"
    if norm in _NO:
        return "no"
    return None


def luhn(digits: str) -> bool:
    total, alt = 0, False
    for d in reversed(digits):
        n = int(d)
        if alt:
            n = n * 2 - 9 if n * 2 > 9 else n * 2
        total += n
        alt = not alt
    return total % 10 == 0


_CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_SECRET = re.compile(r"(?i)\b(cvv|cvc|otp|pin)\s*[:=]?\s*\d{3,8}\b")


def sanitize(text: str) -> tuple[str, bool]:
    """Removes card numbers and CVV/OTP/PIN values so they are never stored or logged."""
    flagged = False

    def card(m):
        nonlocal flagged
        digits = re.sub(r"\D", "", m.group())
        if luhn(digits):
            flagged = True
            return "[REDACTED]"
        return m.group()

    out = _CARD.sub(card, text)
    out2 = _SECRET.sub("[REDACTED]", out)
    return out2, flagged or out2 != out


def choice_index(text: str, n: int) -> int | None:
    m = re.fullmatch(r"\s*(\d{1,2})\s*[.)]?\s*", text.translate(str.maketrans("౦౧౨౩౪౫౬౭౮౯", "0123456789")))
    if m and 1 <= int(m.group(1)) <= n:
        return int(m.group(1)) - 1
    return None
