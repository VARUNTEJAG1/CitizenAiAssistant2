import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import generate_otp, hash_otp, verify_otp_hash
from app.models import OtpCode, User

log = logging.getLogger("otp")


def find_user(db: Session, identifier: str) -> User | None:
    ident = identifier.strip()
    col = User.email if "@" in ident else User.phone
    ident = ident.lower() if "@" in ident else ident.replace(" ", "")
    return db.scalar(select(User).where(col == ident))


def issue_otp(db: Session, user: User) -> str:
    """Creates an OTP and 'delivers' it. Delivery is SANDBOX_SIMULATED: the code is only logged."""
    s = get_settings()
    code = generate_otp()
    db.add(OtpCode(
        user_id=user.id, code_hash=hash_otp(str(user.id), code),
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=s.otp_ttl_seconds),
    ))
    db.commit()
    if s.otp_dev_echo:
        log.info("SANDBOX OTP for user %s: %s", user.id, code)
    return code


def check_otp(db: Session, user: User, code: str) -> tuple[bool, str]:
    s = get_settings()
    otp = db.scalar(
        select(OtpCode).where(OtpCode.user_id == user.id, OtpCode.consumed_at.is_(None))
        .order_by(OtpCode.created_at.desc()).limit(1)
    )
    if otp is None:
        return False, "no_active_otp"
    if otp.expires_at < datetime.now(timezone.utc):
        return False, "expired"
    if otp.attempts >= s.otp_max_attempts:
        return False, "too_many_attempts"
    if not verify_otp_hash(str(user.id), code, otp.code_hash):
        otp.attempts += 1
        db.commit()
        return False, "invalid_code"
    otp.consumed_at = datetime.now(timezone.utc)
    user.is_verified = True
    db.commit()
    return True, "ok"
