from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import get_db
from app.models import Upload

router = APIRouter(prefix="/uploads", tags=["uploads"])


@router.get("/{upload_id}/file")
def get_upload_file(
    upload_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Serve a stored image (used for thumbnails/previews in the UI)."""
    upload = db.get(Upload, upload_id)
    path = settings.upload_path / upload.stored_filename if upload else None
    if not upload or not path.is_file():
        raise AppError(404, "not_found", "That image does not exist.")
    return FileResponse(
        path,
        media_type=upload.mime_type,
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )
