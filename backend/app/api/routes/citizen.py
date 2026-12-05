from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.db import get_db
from app.models import CitizenProfile, User
from app.schemas.auth import ProfileIn, ProfileOut

router = APIRouter(prefix="/api/citizen", tags=["citizen"])


@router.get("/profile", response_model=ProfileOut)
def get_profile(user: User = CurrentUser, db: Session = Depends(get_db)):
    return user.profile or CitizenProfile(user_id=user.id)


@router.put("/profile", response_model=ProfileOut)
def put_profile(body: ProfileIn, user: User = CurrentUser, db: Session = Depends(get_db)):
    profile = user.profile
    if profile is None:
        profile = CitizenProfile(user_id=user.id)
        db.add(profile)
    for k, v in body.model_dump().items():
        setattr(profile, k, v)
    db.commit()
    return profile
