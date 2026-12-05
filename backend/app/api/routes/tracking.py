from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.db import get_db
from app.models import ApplicationEvent, User
from app.schemas.records import ApplicationDetail, ApplicationOut
from app.services.applications import find_own_application

router = APIRouter(prefix="/api/tracking", tags=["tracking"])


@router.get("/{reference}", response_model=ApplicationDetail)
def track(reference: str, user: User = CurrentUser, db: Session = Depends(get_db)):
    """Status and milestone history for one of the citizen's own applications, by reference number."""
    app = find_own_application(db, user, reference)
    if app is None:
        raise HTTPException(404, "Application not found")
    events = db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)
                        .order_by(ApplicationEvent.created_at)).all()
    return {**ApplicationOut.model_validate(app).model_dump(), "events": events}
