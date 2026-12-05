import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import AdminUser
from app.core.db import get_db
from app.models import Application, AuditLog, KnowledgeDocument, User
from app.core.security import hash_password
from app.schemas.auth import ResetPassword, UserOut
from app.schemas.records import ApplicationOut, AuditLogOut
from app.schemas.service import KnowledgeDocOut, VerificationUpdate
from app.services.audit import log_event
from app.services.applications import set_status
from app.services.health import integration_health

router = APIRouter(prefix="/api/admin", tags=["admin"])


class ActiveToggle(BaseModel):
    is_active: bool


@router.get("/users", response_model=list[UserOut])
def list_users(role: str | None = None, limit: int = Query(50, le=200), offset: int = 0,
               admin: User = AdminUser, db: Session = Depends(get_db)):
    stmt = select(User).order_by(User.created_at.desc()).limit(limit).offset(offset)
    if role:
        stmt = stmt.where(User.role == role)
    return db.scalars(stmt).all()


@router.patch("/users/{user_id}", response_model=UserOut)
def set_user_active(user_id: uuid.UUID, body: ActiveToggle, admin: User = AdminUser, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    if user.id == admin.id and not body.is_active:
        raise HTTPException(409, "Admins cannot deactivate themselves")
    user.is_active = body.is_active
    db.commit()
    log_event(db, action="user_active_changed", actor_type="admin", user_id=admin.id, entity_type="user",
              entity_id=user.id, details={"is_active": body.is_active})
    return user


@router.get("/applications", response_model=list[ApplicationOut])
def all_applications(status: str | None = None, limit: int = Query(50, le=200), offset: int = 0,
                     admin: User = AdminUser, db: Session = Depends(get_db)):
    stmt = select(Application).order_by(Application.created_at.desc()).limit(limit).offset(offset)
    if status:
        stmt = stmt.where(Application.status == status)
    return db.scalars(stmt).all()


@router.get("/audit-logs", response_model=list[AuditLogOut])
def audit_logs(agent: str | None = None, outcome: str | None = None, action: str | None = None,
               user_id: uuid.UUID | None = None, limit: int = Query(100, le=500), offset: int = 0,
               admin: User = AdminUser, db: Session = Depends(get_db)):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)
    for col, val in ((AuditLog.agent, agent), (AuditLog.outcome, outcome),
                     (AuditLog.action, action), (AuditLog.user_id, user_id)):
        if val is not None:
            stmt = stmt.where(col == val)
    return db.scalars(stmt).all()


@router.get("/knowledge-documents", response_model=list[KnowledgeDocOut])
def knowledge_documents(admin: User = AdminUser, db: Session = Depends(get_db)):
    return db.scalars(select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc())).all()


@router.patch("/knowledge-documents/{doc_id}/verification", response_model=KnowledgeDocOut)
def set_verification(doc_id: uuid.UUID, body: VerificationUpdate, admin: User = AdminUser,
                     db: Session = Depends(get_db)):
    doc = db.get(KnowledgeDocument, doc_id)
    if doc is None:
        raise HTTPException(404, "Knowledge document not found")
    doc.verification_status = body.verification_status
    db.commit()
    log_event(db, action="knowledge_verification_changed", actor_type="admin", user_id=admin.id,
              entity_type="knowledge_document", entity_id=doc.id, details={"status": body.verification_status})
    return doc


class StatusBody(BaseModel):
    status: str = Field(pattern="^(under_review|documents_required|approved|rejected)$")
    note: str | None = Field(default=None, max_length=500)


@router.patch("/applications/{app_id}/status", response_model=ApplicationOut)
def change_status(app_id: uuid.UUID, body: StatusBody, admin: User = AdminUser, db: Session = Depends(get_db)):
    """Stands in for the department officer. Writes a timeline event and notifies the citizen."""
    app = db.get(Application, app_id)
    if app is None:
        raise HTTPException(404, "Application not found")
    return set_status(db, app, body.status, body.note, admin)


@router.get("/integrations")
def integrations(admin: User = AdminUser, db: Session = Depends(get_db)):
    return integration_health(db)


@router.get("/agent-activity")
def agent_activity(admin: User = AdminUser, db: Session = Depends(get_db)):
    """Per-agent counts by outcome, plus the most recent refusals."""
    rows = db.execute(select(AuditLog.agent, AuditLog.outcome, func.count()).where(AuditLog.agent.is_not(None))
                      .group_by(AuditLog.agent, AuditLog.outcome)).all()
    summary: dict[str, dict[str, int]] = {}
    for agent, outcome, n in rows:
        summary.setdefault(agent, {})[outcome] = n
    refusals = db.scalars(select(AuditLog).where(AuditLog.outcome == "refused").order_by(AuditLog.created_at.desc())
                          .limit(25)).all()
    return {"agents": summary, "recent_refusals": [AuditLogOut.model_validate(r).model_dump(mode="json") for r in refusals]}


@router.post("/users/{user_id}/reset-password", status_code=204)
def reset_password(user_id: uuid.UUID, body: ResetPassword, admin: User = AdminUser, db: Session = Depends(get_db)):
    """For a citizen who forgot their password (there is no email service to send a reset link)."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    user.password_hash, user.failed_logins, user.locked_until = hash_password(body.new_password), 0, None
    db.commit()
    log_event(db, action="password_reset_by_admin", actor_type="admin", user_id=admin.id, entity_type="user", entity_id=user.id)
