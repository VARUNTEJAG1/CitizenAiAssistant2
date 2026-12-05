from sqlalchemy import select

from app.agents.application import latest_application
from app.agents.common import db_of, load_user, trace
from app.agents.messages import t
from app.models import ApplicationEvent, GovernmentService
from app.services.applications import find_own_application


def tracking_agent(state, config):
    """Application Tracking Agent: reads status and history from the database, for the citizen's own applications."""
    db, lang = db_of(config), state["language"]
    user = load_user(db, state)
    ref = state.get("tool_results", {}).get("reference")
    app = find_own_application(db, user, ref) if ref else latest_application(db, user)
    if app is None:
        return {"reply": t("track_missing", lang) if ref else t("no_application", lang)}
    events = db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)
                        .order_by(ApplicationEvent.created_at)).all()
    svc = db.get(GovernmentService, app.service_id)
    history = " > ".join(f"{e.status} ({e.created_at:%d %b})" for e in events)
    trace(db, state, "application_tracking", "status_read", details={"reference": app.reference_number})
    return {"reply": t("track", lang, ref=app.reference_number, service=svc.name_te if lang == "te" else svc.name_en,
                       status=app.status, history=history)}
