import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin


class GovernmentService(Base, IdMixin, TimestampMixin):
    __tablename__ = "government_services"

    code: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    name_en: Mapped[str] = mapped_column(String(200))
    name_te: Mapped[str] = mapped_column(String(300))
    department: Mapped[str] = mapped_column(String(150), index=True)
    description_en: Mapped[str] = mapped_column(Text, default="")
    description_te: Mapped[str] = mapped_column(Text, default="")
    # List of {key, label_en, label_te, type, required}. Source of truth for guided filling.
    required_fields: Mapped[list] = mapped_column(JSONB, default=list)
    required_documents: Mapped[list] = mapped_column(JSONB, default=list)
    fee_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    fee_currency: Mapped[str] = mapped_column(String(3), default="INR")
    source_url: Mapped[str | None] = mapped_column(String(500))
    verification_status: Mapped[str] = mapped_column(String(20), default="unverified")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class KnowledgeDocument(Base, IdMixin, TimestampMixin):
    __tablename__ = "knowledge_documents"

    title: Mapped[str] = mapped_column(String(300))
    department: Mapped[str] = mapped_column(String(150), index=True)
    service_code: Mapped[str | None] = mapped_column(String(50), index=True)
    source_url: Mapped[str | None] = mapped_column(String(500))
    publication_date: Mapped[date | None] = mapped_column(Date)
    language: Mapped[str] = mapped_column(String(5), default="en")
    verification_status: Mapped[str] = mapped_column(String(20), default="unverified")
    file_path: Mapped[str | None] = mapped_column(String(500))
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    ingested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
