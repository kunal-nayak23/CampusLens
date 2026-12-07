from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.schemas.upload import UploadOut


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    module: str
    status: str
    note: str
    options: dict[str, Any] | None
    result: dict[str, Any] | None
    error: str | None
    created_at: datetime
    uploads: list[UploadOut]


class HistoryPage(BaseModel):
    items: list[HistoryOut]
    total: int
