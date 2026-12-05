import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from app.schemas.common import ORMModel


class DraftCreate(BaseModel):
    service_code: str
    language: str = "en"


class DraftUpdate(BaseModel):
    collected_data: dict[str, Any]


class DraftOut(ORMModel):
    id: uuid.UUID
    service_id: uuid.UUID
    status: str
    language: str
    collected_data: dict
    missing_fields: list[str] = []
    created_at: datetime
    updated_at: datetime


class EventOut(ORMModel):
    status: str
    note: str | None
    created_at: datetime


class ApplicationOut(ORMModel):
    id: uuid.UUID
    reference_number: str | None
    service_id: uuid.UUID
    status: str
    data: dict
    integration_mode: str
    submitted_at: datetime | None
    created_at: datetime


class ApplicationDetail(ApplicationOut):
    events: list[EventOut] = []


class DocumentOut(ORMModel):
    id: uuid.UUID
    draft_id: uuid.UUID | None
    doc_type: str | None
    filename: str
    content_type: str
    size_bytes: int
    validation_status: str
    created_at: datetime


class AppointmentOut(ORMModel):
    id: uuid.UUID
    service_id: uuid.UUID
    slot_start: datetime
    slot_end: datetime
    location: str | None
    status: str
    booking_reference: str
    integration_mode: str


class PaymentOut(ORMModel):
    id: uuid.UUID
    application_id: uuid.UUID | None
    amount: Decimal
    currency: str
    status: str
    gateway: str
    receipt_number: str | None
    integration_mode: str
    created_at: datetime


class NotificationOut(ORMModel):
    id: uuid.UUID
    channel: str
    title: str
    body: str
    delivery_status: str
    integration_mode: str
    is_read: bool
    created_at: datetime


class AuditLogOut(ORMModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    actor_type: str
    agent: str | None
    action: str
    entity_type: str | None
    entity_id: str | None
    outcome: str
    details: dict | None
    created_at: datetime
