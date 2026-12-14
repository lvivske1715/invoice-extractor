from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sha256: str
    source: str
    filename: str
    sender: str | None
    status: str
    has_text: bool
    created_at: datetime


class DocumentDetail(DocumentOut):
    text: str | None


class ExtractionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    run_id: int
    is_valid: bool
    data: dict[str, Any]
    created_at: datetime


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider: str
    model: str
    prompt_version: str
    status: str
    attempts: int
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int | None
    error: str | None
    created_at: datetime
