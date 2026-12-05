from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import AdminUser
from app.core.db import get_db
from app.models import GovernmentService, User
from app.schemas.service import ServiceIn, ServiceOut, ServiceUpdate
from app.services.audit import log_event

router = APIRouter(prefix="/api/services", tags=["services"])


@router.get("", response_model=list[ServiceOut])
def list_services(q: str | None = None, department: str | None = None, db: Session = Depends(get_db)):
    stmt = select(GovernmentService).where(GovernmentService.is_active.is_(True))
    if department:
        stmt = stmt.where(GovernmentService.department == department)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(GovernmentService.name_en.ilike(like), GovernmentService.name_te.ilike(like),
                              GovernmentService.description_en.ilike(like)))
    return db.scalars(stmt.order_by(GovernmentService.name_en)).all()


@router.get("/{code}", response_model=ServiceOut)
def get_service(code: str, db: Session = Depends(get_db)):
    svc = db.scalar(select(GovernmentService).where(GovernmentService.code == code))
    if svc is None or not svc.is_active:
        raise HTTPException(404, "Service not found")
    return svc


@router.post("", response_model=ServiceOut, status_code=201)
def create_service(body: ServiceIn, admin: User = AdminUser, db: Session = Depends(get_db)):
    if db.scalar(select(GovernmentService).where(GovernmentService.code == body.code)):
        raise HTTPException(409, "Service code already exists")
    data = body.model_dump(mode="json")
    svc = GovernmentService(**data)
    db.add(svc)
    db.commit()
    log_event(db, action="service_created", actor_type="admin", user_id=admin.id,
              entity_type="service", entity_id=svc.id, details={"code": svc.code})
    return svc


@router.put("/{code}", response_model=ServiceOut)
def update_service(code: str, body: ServiceUpdate, admin: User = AdminUser, db: Session = Depends(get_db)):
    svc = db.scalar(select(GovernmentService).where(GovernmentService.code == code))
    if svc is None:
        raise HTTPException(404, "Service not found")
    changes = body.model_dump(mode="json", exclude_none=True)
    for k, v in changes.items():
        setattr(svc, k, v)
    db.commit()
    log_event(db, action="service_updated", actor_type="admin", user_id=admin.id,
              entity_type="service", entity_id=svc.id, details={"fields": sorted(changes)})
    return svc


@router.delete("/{code}", status_code=204)
def deactivate_service(code: str, admin: User = AdminUser, db: Session = Depends(get_db)):
    svc = db.scalar(select(GovernmentService).where(GovernmentService.code == code))
    if svc is None:
        raise HTTPException(404, "Service not found")
    svc.is_active = False
    db.commit()
    log_event(db, action="service_deactivated", actor_type="admin", user_id=admin.id,
              entity_type="service", entity_id=svc.id)
