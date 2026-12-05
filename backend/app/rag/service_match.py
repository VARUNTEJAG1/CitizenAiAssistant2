import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import GovernmentService


def infer_service_code(db: Session, query: str) -> str | None:
    """If the question names exactly one known service, return its code so answers cannot come from
    another service's documents. The service's first distinctive word is the match key."""
    low = query.lower()
    hits = []
    for svc in db.scalars(select(GovernmentService).where(GovernmentService.is_active.is_(True))):
        en = re.sub(r"^new\s+", "", svc.name_en.lower()).split()
        te = re.sub(r"^కొత్త\s+", "", svc.name_te).split()
        if (en and re.search(rf"\b{re.escape(en[0])}\b", low)) or (te and te[0] in query):
            hits.append(svc.code)
    return hits[0] if len(hits) == 1 else None
