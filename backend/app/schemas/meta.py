from datetime import datetime

from pydantic import BaseModel


class Limits(BaseModel):
    max_upload_mb: int
    max_files_per_request: int
    allowed_mime_types: list[str]


class HealthOut(BaseModel):
    status: str  # ok | degraded
    app: str
    version: str
    environment: str
    database: str  # ok | error
    gemini_configured: bool
    limits: Limits
    server_time: datetime


class StatsOut(BaseModel):
    submissions: int
    images: int
    documents: int
    users: int
    by_module: dict[str, int]
