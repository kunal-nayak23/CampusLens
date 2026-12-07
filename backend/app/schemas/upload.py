from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UploadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    position: int
    label: str
    original_filename: str
    mime_type: str
    size_bytes: int
    width: int
    height: int
    created_at: datetime
