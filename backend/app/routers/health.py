from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import ALLOWED_MIME_TYPES, Settings, get_settings
from app.db.session import get_db
from app.schemas.meta import HealthOut, Limits

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
def health(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        db.execute(text("SELECT 1"))
        db_state = "ok"
    except Exception:
        db_state = "error"
    return HealthOut(
        status="ok" if db_state == "ok" else "degraded",
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database=db_state,
        gemini_configured=settings.gemini_configured,  # boolean only - the key is never exposed
        limits=Limits(
            max_upload_mb=settings.max_upload_mb,
            max_files_per_request=settings.max_files_per_request,
            allowed_mime_types=ALLOWED_MIME_TYPES,
        ),
        server_time=datetime.now(timezone.utc),
    )
