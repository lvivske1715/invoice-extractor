from datetime import datetime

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
