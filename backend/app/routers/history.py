from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import get_db
from app.models import ProcessingHistory
from app.schemas.common import Module
from app.schemas.history import HistoryOut, HistoryPage
from app.services import upload_service

router = APIRouter(prefix="/history", tags=["history"])


@router.get("", response_model=HistoryPage)
def list_history(
    module: Module | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    base = select(ProcessingHistory)
    count_q = select(func.count()).select_from(ProcessingHistory)
    if module:
        base = base.where(ProcessingHistory.module == module.value)
        count_q = count_q.where(ProcessingHistory.module == module.value)
    items = db.scalars(
        base.options(selectinload(ProcessingHistory.uploads))
        .order_by(ProcessingHistory.created_at.desc(), ProcessingHistory.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return HistoryPage(items=items, total=db.scalar(count_q) or 0)


def _get_or_404(db: Session, history_id: int) -> ProcessingHistory:
    item = db.get(ProcessingHistory, history_id)
    if not item:
        raise AppError(404, "not_found", "That record does not exist.")
    return item


@router.get("/{history_id}", response_model=HistoryOut)
def get_history(history_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, history_id)


@router.delete("/{history_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_history(
    history_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    upload_service.delete_history(db, settings, _get_or_404(db, history_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
