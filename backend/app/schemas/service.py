import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class FieldSpec(BaseModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    label_en: str
    label_te: str
    type: str = "text"  # text | date | number | choice
    required: bool = True


class ServiceIn(BaseModel):
    code: str = Field(pattern=r"^[a-z][a-z0-9_]{2,49}$")
    name_en: str
    name_te: str
    department: str
    description_en: str = ""
    description_te: str = ""
    required_fields: list[FieldSpec] = []
    required_documents: list[str] = []
    fee_amount: Decimal = Field(default=Decimal("0"), ge=0)
    fee_currency: str = "INR"
    source_url: str | None = None
    verification_status: str = "unverified"


class ServiceUpdate(BaseModel):
    name_en: str | None = None
    name_te: str | None = None
    department: str | None = None
    description_en: str | None = None
    description_te: str | None = None
    required_fields: list[FieldSpec] | None = None
    required_documents: list[str] | None = None
    fee_amount: Decimal | None = Field(default=None, ge=0)
    source_url: str | None = None
    verification_status: str | None = None
    is_active: bool | None = None


class ServiceOut(ORMModel):
    id: uuid.UUID
    code: str
    name_en: str
    name_te: str
    department: str
    description_en: str
    description_te: str
    required_fields: list
    required_documents: list
    fee_amount: Decimal
    fee_currency: str
    source_url: str | None
    verification_status: str
    is_active: bool


class KnowledgeDocOut(ORMModel):
    id: uuid.UUID
    title: str
    department: str
    service_code: str | None
    source_url: str | None
    publication_date: date | None
    language: str
    verification_status: str
    chunk_count: int
    ingested_at: datetime | None


class VerificationUpdate(BaseModel):
    verification_status: str = Field(pattern=r"^(unverified|verified|rejected)$")
