import uuid

from sqlalchemy.orm import Session

from app.adapters import ivr_sandbox, whatsapp_sandbox
from app.models import Notification, User
from app.services.audit import log_event


def create_web_notification(db: Session, user_id: uuid.UUID, title: str, body: str) -> Notification:
    """Web notifications live in our own database, so they are a REAL integration."""
    n = Notification(user_id=user_id, channel="web", title=title, body=body, integration_mode="REAL")
    db.add(n)
    db.commit()
    return n


def notify(db: Session, user: User, title: str, body: str, channels: tuple[str, ...] = ("web",)) -> list[Notification]:
    """Sends on each channel and records the real outcome. WhatsApp and SMS are sandboxes."""
    out = []
    for ch in dict.fromkeys(channels):
        if ch == "web":
            out.append(create_web_notification(db, user.id, title, body))
            continue
        if ch not in ("whatsapp", "sms"):
            continue
        resp = (whatsapp_sandbox if ch == "whatsapp" else ivr_sandbox)
        resp = resp.send_message(user.phone, body) if ch == "whatsapp" else resp.send_sms(user.phone, body)
        n = Notification(user_id=user.id, channel=ch, title=title, body=body, integration_mode=resp["integration_mode"],
                         delivery_status="delivered" if resp["ok"] else "failed")
        db.add(n)
        db.commit()
        log_event(db, action="notification_sent", actor_type="agent", agent="notification", user_id=user.id,
                  entity_type="notification", entity_id=n.id, outcome="success" if resp["ok"] else "error",
                  details={"channel": ch, "integration_mode": resp["integration_mode"],
                           "reason": resp.get("reason")})
        out.append(n)
    return out
