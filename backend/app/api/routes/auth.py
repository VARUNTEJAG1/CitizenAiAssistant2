from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas.auth import (ChangePassword, LoginRequest, OtpIssued, OtpRequest, OtpVerify, RegisterRequest, TokenOut,
                              UserOut, UserUpdate)
from app.services.audit import log_event
from app.services.otp import check_otp, find_user, issue_otp

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _issued(code: str | None, message: str) -> OtpIssued:
    echo = get_settings().otp_dev_echo
    return OtpIssued(message=message, delivery="SANDBOX_SIMULATED", dev_otp=code if echo else None)


def _otp_only():
    if get_settings().auth_mode != "otp":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "OTP sign-in is switched off. Sign in with your password.")


def _token(user: User) -> TokenOut:
    return TokenOut(access_token=create_access_token(str(user.id), user.role), user=UserOut.model_validate(user))


@router.post("/register", response_model=OtpIssued | TokenOut, status_code=201)
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    email = body.email.lower() if body.email else None
    phone = body.phone.replace(" ", "") if body.phone else None
    clash = db.scalar(select(User).where((User.email == email) if email else (User.phone == phone)))
    if not clash and email and phone:
        clash = db.scalar(select(User).where(User.phone == phone))
    if clash:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with these details already exists")
    password_mode = get_settings().auth_mode == "password"
    if password_mode and not body.password:
        raise HTTPException(422, "Choose a password of at least 8 characters")
    user = User(full_name=body.full_name, email=email, phone=phone, role="citizen",
                preferred_language=body.preferred_language,
                password_hash=hash_password(body.password) if password_mode else None,
                is_verified=password_mode)
    db.add(user)
    db.commit()
    if password_mode:
        # Note: the email or phone is not proven to belong to the person (no OTP in this mode).
        log_event(db, action="user_registered", actor_type="user", user_id=user.id, entity_type="user",
                  entity_id=user.id, details={"method": "password"})
        return _token(user)
    code = issue_otp(db, user)
    log_event(db, action="user_registered", actor_type="user", user_id=user.id, entity_type="user", entity_id=user.id)
    return _issued(code, "Account created. Enter the OTP to verify.")


@router.post("/request-otp", response_model=OtpIssued)
def request_otp(body: OtpRequest, db: Session = Depends(get_db)):
    _otp_only()
    user = find_user(db, body.identifier)
    if user is None or not user.is_active:
        # Same response either way so accounts cannot be enumerated.
        return _issued(None, "If the account exists, an OTP has been sent.")
    code = issue_otp(db, user)
    log_event(db, action="otp_requested", actor_type="user", user_id=user.id)
    return _issued(code, "If the account exists, an OTP has been sent.")


@router.post("/verify-otp", response_model=TokenOut)
def verify_otp(body: OtpVerify, db: Session = Depends(get_db)):
    _otp_only()
    user = find_user(db, body.identifier)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid code")
    ok, reason = check_otp(db, user, body.code)
    if not ok:
        log_event(db, action="otp_failed", actor_type="user", user_id=user.id, outcome="refused",
                  details={"reason": reason})
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired code")
    log_event(db, action="login_success", actor_type="user", user_id=user.id, details={"role": user.role})
    return _token(user)


@router.post("/login", response_model=TokenOut)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    """Email or phone plus password. Five wrong passwords lock the account for 15 minutes."""
    s = get_settings()
    if s.auth_mode != "password":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Password sign-in is switched off. Use the one-time code.")
    generic = HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email, phone or password")
    user = find_user(db, body.identifier)
    now = datetime.now(timezone.utc)
    if user is None or not user.is_active:
        verify_password(body.password, None)
        raise generic
    if user.locked_until and user.locked_until > now:
        log_event(db, action="login_blocked_locked", actor_type="user", user_id=user.id, outcome="refused")
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many wrong passwords. Try again in a few minutes.")
    if not verify_password(body.password, user.password_hash):
        user.failed_logins += 1
        locked = user.failed_logins >= s.max_login_attempts
        if locked:
            user.locked_until, user.failed_logins = now + timedelta(minutes=s.lockout_minutes), 0
        db.commit()
        log_event(db, action="login_failed", actor_type="user", user_id=user.id, outcome="refused",
                  details={"locked": locked})
        raise generic
    user.failed_logins, user.locked_until = 0, None
    db.commit()
    log_event(db, action="login_success", actor_type="user", user_id=user.id,
              details={"role": user.role, "method": "password"})
    return _token(user)


@router.post("/change-password", status_code=204)
def change_password(body: ChangePassword, user: User = CurrentUser, db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        log_event(db, action="password_change_refused", actor_type="user", user_id=user.id, outcome="refused")
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    log_event(db, action="password_changed", actor_type="user", user_id=user.id)


@router.get("/me", response_model=UserOut)
def me(user: User = CurrentUser):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(body: UserUpdate, user: User = CurrentUser, db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    db.commit()
    return user
