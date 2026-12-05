import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.db import get_db
from app.models import Application, ApplicationDraft, ApplicationEvent, GovernmentService, User
from app.schemas.records import ApplicationDetail, ApplicationOut, DraftCreate, DraftOut, DraftUpdate
from app.services.audit import log_event
from app.services.errors import ServiceError
from app.services import applications as app_svc
from app.services.drafts import draft_view

router = APIRouter(prefix="/api/applications", tags=["applications"])
ACTIVE = ("collecting", "awaiting_confirmation")


def _own_draft(db: Session, user: User, draft_id: uuid.UUID) -> ApplicationDraft:
    d = db.get(ApplicationDraft, draft_id)
    if d is None or d.user_id != user.id:
        raise HTTPException(404, "Draft not found")
    return d


@router.post("/drafts", response_model=DraftOut, status_code=201)
def create_draft(body: DraftCreate, user: User = CurrentUser, db: Session = Depends(get_db)):
    svc = app_svc.get_service(db, body.service_code)
    draft = app_svc.get_or_create_draft(db, user, svc, body.language)
    return draft_view(draft, svc)


@router.get("/drafts", response_model=list[DraftOut])
def list_drafts(user: User = CurrentUser, db: Session = Depends(get_db)):
    rows = db.scalars(select(ApplicationDraft).where(
        ApplicationDraft.user_id == user.id, ApplicationDraft.status.in_(ACTIVE))
        .order_by(ApplicationDraft.updated_at.desc())).all()
    return [draft_view(d, db.get(GovernmentService, d.service_id)) for d in rows]


@router.get("/drafts/{draft_id}", response_model=DraftOut)
def get_draft(draft_id: uuid.UUID, user: User = CurrentUser, db: Session = Depends(get_db)):
    d = _own_draft(db, user, draft_id)
    return draft_view(d, db.get(GovernmentService, d.service_id))


@router.patch("/drafts/{draft_id}", response_model=DraftOut)
def update_draft(draft_id: uuid.UUID, body: DraftUpdate, user: User = CurrentUser, db: Session = Depends(get_db)):
    d = _own_draft(db, user, draft_id)
    svc = db.get(GovernmentService, d.service_id)
    if d.status not in app_svc.ACTIVE:
        raise HTTPException(409, "Draft is no longer editable")
    app_svc.set_fields(db, d, svc, body.collected_data)
    return draft_view(d, svc)


@router.post("/drafts/{draft_id}/review")
def review(draft_id: uuid.UUID, user: User = CurrentUser, db: Session = Depends(get_db)):
    """Returns the review summary. Nothing is submitted until /confirm-submit is called."""
    d = _own_draft(db, user, draft_id)
    svc = db.get(GovernmentService, d.service_id)
    try:
        return app_svc.review_draft(db, d, svc)
    except ServiceError as e:
        if e.code == "incomplete":
            return JSONResponse(status_code=409, content={
                "detail": e.message,
                "missing_fields": [f["key"] for f in app_svc.missing_fields(svc, d.collected_data)],
                "missing_documents": app_svc.missing_documents(db, d, svc)})
        raise


class ConfirmBody(BaseModel):
    review_hash: str


@router.post("/drafts/{draft_id}/confirm-submit", response_model=ApplicationOut, status_code=201)
def confirm_submit(draft_id: uuid.UUID, body: ConfirmBody, user: User = CurrentUser, db: Session = Depends(get_db)):
    d = _own_draft(db, user, draft_id)
    svc = db.get(GovernmentService, d.service_id)
    app_svc.confirm_draft(db, d, svc, body.review_hash)
    return app_svc.submit_confirmed_draft(db, d, svc, user)


@router.get("/track/{reference}", response_model=ApplicationDetail)
def track(reference: str, user: User = CurrentUser, db: Session = Depends(get_db)):
    app = app_svc.find_own_application(db, user, reference)
    if app is None:
        raise HTTPException(404, "Application not found")
    events = db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)
                        .order_by(ApplicationEvent.created_at)).all()
    return {**ApplicationOut.model_validate(app).model_dump(), "events": events}


@router.delete("/drafts/{draft_id}", status_code=204)
def abandon_draft(draft_id: uuid.UUID, user: User = CurrentUser, db: Session = Depends(get_db)):
    d = _own_draft(db, user, draft_id)
    d.status = "abandoned"
    db.commit()
    log_event(db, action="draft_abandoned", actor_type="user", user_id=user.id, entity_type="draft", entity_id=d.id)


@router.get("", response_model=list[ApplicationOut])
def list_applications(user: User = CurrentUser, db: Session = Depends(get_db)):
    return db.scalars(select(Application).where(Application.user_id == user.id)
                      .order_by(Application.created_at.desc())).all()


@router.get("/{app_id}", response_model=ApplicationDetail)
def get_application(app_id: uuid.UUID, user: User = CurrentUser, db: Session = Depends(get_db)):
    app = db.get(Application, app_id)
    if app is None or app.user_id != user.id:
        raise HTTPException(404, "Application not found")
    events = db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)
                        .order_by(ApplicationEvent.created_at)).all()
    return {**ApplicationOut.model_validate(app).model_dump(), "events": events}
