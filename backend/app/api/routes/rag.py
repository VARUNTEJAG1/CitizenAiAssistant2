from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.db import get_db
from app.models import User
from app.rag.answer import build_answer
from app.rag.retriever import retrieve
from app.schemas.rag import RagQuery, RagResponse
from app.services.audit import log_event

router = APIRouter(prefix="/api/rag", tags=["rag"])


@router.post("/query", response_model=RagResponse)
def query(body: RagQuery, user: User = CurrentUser, db: Session = Depends(get_db)):
    result = retrieve(db, body.query, language=body.language, service_code=body.service_code,
                      department=body.department)
    ans = build_answer(body.query, result)
    real = result.embedding_provider == "gemini" and ans.mode == "gemini"
    # The query text is not logged because it can contain personal details.
    log_event(db, action="rag_query", actor_type="agent", agent="rag_retrieval", user_id=user.id,
              details={"status": ans.status, "language": ans.language, "hits": len(ans.citations),
                       "top_doc": ans.citations[0]["title"] if ans.citations else None,
                       "answer_mode": ans.mode, "query_length": len(body.query)})
    return RagResponse(status=ans.status, language=ans.language, answer=ans.text, citations=ans.citations,
                       answer_mode=ans.mode, embedding_provider=result.embedding_provider,
                       service_scope=result.service_scope,
                       integration_mode="REAL" if real else "LOCAL_FALLBACK")
