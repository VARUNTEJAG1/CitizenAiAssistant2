import operator
from typing import Annotated, TypedDict


class ChatState(TypedDict, total=False):
    # Persisted across turns (checkpointed)
    messages: Annotated[list, operator.add]
    user_id: str
    conversation_id: str
    language: str  # en | te, preserved across the conversation
    channel: str  # web | whatsapp | ivr
    flow: str | None  # apply | book | reschedule
    awaiting_field: str | None  # a field key, __service__, __slot__ or documents
    options: list  # numbered choices currently offered
    active_service_code: str | None
    active_draft_id: str | None
    target_id: str | None
    # Reset every turn
    input: str
    intent: str | None
    redacted: bool
    reply: str | None
    pending_action: dict | None
    confirmed_action: dict | None
    tool_results: dict
    safety_flags: list
    claims: list
    verified: list
    notify: list
    audit_trail: Annotated[list, operator.add]
