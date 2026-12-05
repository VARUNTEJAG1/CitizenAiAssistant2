import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


def log_event(
    db: Session,
    *,
    action: str,
    actor_type: str = "system",
    user_id: uuid.UUID | None = None,
    agent: str | None = None,
    entity_type: str | None = None,
    entity_id: Any = None,
    outcome: str = "success",
    details: dict | None = None,
) -> AuditLog:
    """Write an audit row and commit immediately so refusals survive a rolled-back request."""
    row = AuditLog(
        user_id=user_id, actor_type=actor_type, agent=agent, action=action,
        entity_type=entity_type, entity_id=str(entity_id) if entity_id else None,
        outcome=outcome, details=details,
    )
    db.add(row)
    db.commit()
    return row
