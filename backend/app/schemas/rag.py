from pydantic import BaseModel, Field


class RagQuery(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    service_code: str | None = None
    department: str | None = None
    language: str | None = Field(default=None, pattern="^(en|te)$")


class RagResponse(BaseModel):
    status: str  # FOUND | NOT_FOUND
    language: str
    answer: str
    citations: list[dict]
    answer_mode: str
    embedding_provider: str
    service_scope: str | None = None
    integration_mode: str  # REAL when Gemini is used, LOCAL_FALLBACK for offline hashing/extractive
