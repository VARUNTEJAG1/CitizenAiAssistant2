import uuid

from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.common import sanitize
from app.agents.graph import get_graph
from app.models import ChatMessage, User

FRESH = {"redacted": False, "reply": None, "pending_action": None, "confirmed_action": None, "tool_results": {}, "safety_flags": [],
         "claims": [], "verified": [], "notify": [], "intent": None}


def run_turn(db: Session, user: User, text: str, conversation_id: str | None = None, channel: str = "web",
             meta: dict | None = None) -> dict:
    """One citizen message through the LangGraph orchestrator. If a confirmation is pending, the message
    is the answer to it and the paused graph resumes; otherwise a new turn starts."""
    graph = get_graph()
    # Secrets are removed BEFORE the text enters the graph: LangGraph checkpoints its inputs, so a raw
    # card number would otherwise be written to the checkpoint tables.
    text, redacted = sanitize(text)
    conv = conversation_id or str(uuid.uuid4())
    cfg = {"configurable": {"thread_id": f"{user.id}:{conv}", "db": db}}
    snap = graph.get_state(cfg)
    paused = any(task.interrupts for task in snap.tasks)
    if paused:
        result = graph.invoke(Command(resume=text), cfg)
    else:
        result = graph.invoke({**FRESH, "input": text, "user_id": str(user.id), "conversation_id": conv,
                               "channel": channel, "redacted": redacted, "language": snap.values.get("language") or user.preferred_language}, cfg)
    interrupts = result.get("__interrupt__") or []
    if interrupts:
        payload = interrupts[0].value
        reply, awaiting, action = payload["message"], True, payload["action"]
    else:
        reply, awaiting, action = result.get("reply") or "", False, None
    lang = result.get("language") or user.preferred_language
    db.add(ChatMessage(user_id=user.id, conversation_id=conv, role="user", content=text, channel=channel, language=lang, meta=meta))
    db.add(ChatMessage(user_id=user.id, conversation_id=conv, role="assistant", content=reply, channel=channel,
                       language=lang, meta={"awaiting_confirmation": awaiting, "action": action, "intent": result.get("intent")}))
    db.commit()
    return {"conversation_id": conv, "reply": reply, "language": lang, "intent": result.get("intent"),
            "awaiting_confirmation": awaiting, "action": action, "channel": channel}


def history(db: Session, user: User, conversation_id: str, limit: int = 200) -> list[ChatMessage]:
    return list(db.scalars(select(ChatMessage).where(ChatMessage.user_id == user.id,
                                                     ChatMessage.conversation_id == conversation_id)
                           .order_by(ChatMessage.created_at).limit(limit)))


def find_by_message_id(db: Session, user: User, message_id: str) -> ChatMessage | None:
    """Providers retry webhooks. A repeated provider message id must not be processed twice."""
    return db.scalar(select(ChatMessage).where(ChatMessage.user_id == user.id, ChatMessage.role == "user",
                                               ChatMessage.meta["message_id"].astext == message_id))


def reply_after(db: Session, user: User, user_msg: ChatMessage) -> str:
    nxt = db.scalar(select(ChatMessage).where(ChatMessage.conversation_id == user_msg.conversation_id,
                                              ChatMessage.role == "assistant", ChatMessage.created_at >= user_msg.created_at)
                    .order_by(ChatMessage.created_at).limit(1))
    return nxt.content if nxt else ""
