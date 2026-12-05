import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin


class Application(Base, IdMixin, TimestampMixin):
    __tablename__ = "applications"

    reference_number: Mapped[str | None] = mapped_column(String(50), unique=True, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    service_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("government_services.id"), index=True)
    # submitted | under_review | documents_required | approved | rejected
    status: Mapped[str] = mapped_column(String(30), default="submitted", index=True)
    data: Mapped[dict] = mapped_column(JSONB, default=dict)
    integration_mode: Mapped[str] = mapped_column(String(20), default="SANDBOX_SIMULATED")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ApplicationEvent(Base, IdMixin):
    """Milestone history used by the tracking agent."""

    __tablename__ = "application_events"

    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(30))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ApplicationDraft(Base, IdMixin, TimestampMixin):
    __tablename__ = "application_drafts"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    service_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("government_services.id"))
    application_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("applications.id", ondelete="SET NULL"))
    # collecting | awaiting_confirmation | confirmed | submitted | abandoned
    status: Mapped[str] = mapped_column(String(30), default="collecting", index=True)
    language: Mapped[str] = mapped_column(String(5), default="en")
    collected_data: Mapped[dict] = mapped_column(JSONB, default=dict)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_hash: Mapped[str | None] = mapped_column(String(64))


class Document(Base, IdMixin, TimestampMixin):
    __tablename__ = "documents"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    draft_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("application_drafts.id", ondelete="SET NULL"))
    application_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("applications.id", ondelete="SET NULL"))
    doc_type: Mapped[str | None] = mapped_column(String(50))
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    storage_path: Mapped[str] = mapped_column(String(500))
    extracted_text: Mapped[str | None] = mapped_column(Text)
    extracted_fields: Mapped[dict | None] = mapped_column(JSONB)
    # uploaded | extracted | validated | rejected
    validation_status: Mapped[str] = mapped_column(String(20), default="uploaded")
