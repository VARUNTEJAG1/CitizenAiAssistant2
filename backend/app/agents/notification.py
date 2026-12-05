from app.agents.common import db_of, load_user, trace
from app.services.notifications import notify


def notification_agent(state, config):
    """Notification Agent: sends what the executors queued. Web is real; WhatsApp and SMS are sandboxes."""
    items = state.get("notify") or []
    if not items:
        return {}
    db = db_of(config)
    user = load_user(db, state)
    channels = ("web",) + (("whatsapp",) if state.get("channel") == "whatsapp" else ()) + (("sms",) if state.get("channel") == "ivr" else ())
    sent = 0
    for it in items:
        sent += len(notify(db, user, it["title"], it["body"], channels))
    trace(db, state, "notification", "notifications_dispatched", details={"count": sent, "channels": list(channels)})
    return {}
