import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.db import get_db
from app.models import User
from app.schemas.common import ORMModel
from app.services import chat as chat_svc

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: uuid.UUID | None = None


class ChatOut(BaseModel):
    conversation_id: str
    reply: str
    language: str
    intent: str | None
    awaiting_confirmation: bool
    action: str | None
    channel: str


class MessageOut(ORMModel):
    role: str
    content: str
    language: str
    meta: dict | None
    created_at: datetime


@router.post("", response_model=ChatOut)
def chat(body: ChatIn, user: User = CurrentUser, db: Session = Depends(get_db)):
    return chat_svc.run_turn(db, user, body.message, str(body.conversation_id) if body.conversation_id else None, "web")


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
def messages(conversation_id: uuid.UUID, user: User = CurrentUser, db: Session = Depends(get_db)):
    return chat_svc.history(db, user, str(conversation_id))
