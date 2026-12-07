from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.common import Module
from app.schemas.history import HistoryOut
from app.services import upload_service

router = APIRouter(prefix="/submissions", tags=["submissions"])


@router.post("", response_model=HistoryOut, status_code=status.HTTP_201_CREATED)
async def create_submission(
    module: Module = Form(...),
    files: list[UploadFile] = File(...),
    note: str = Form(""),
    labels: str = Form("", description="JSON list of labels, one per file"),
    options: str = Form("", description="JSON object of module options"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Validate and store images for a module. AI analysis is added in later phases,
    so the record is saved with status `awaiting_ai` and no result."""
    return await upload_service.create_submission(db, settings, module, files, note, labels, options)
