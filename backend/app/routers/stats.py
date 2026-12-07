from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Document, ProcessingHistory, Upload, User
from app.schemas.common import Module
from app.schemas.meta import StatsOut

router = APIRouter(tags=["stats"])


@router.get("/stats", response_model=StatsOut)
def stats(db: Session = Depends(get_db)):
    def count(model) -> int:
        return db.scalar(select(func.count()).select_from(model)) or 0

    rows = db.execute(
        select(ProcessingHistory.module, func.count()).group_by(ProcessingHistory.module)
    ).all()
    by_module = {m.value: 0 for m in Module}
    by_module.update({module: n for module, n in rows})
    return StatsOut(
        submissions=count(ProcessingHistory),
        images=count(Upload),
        documents=count(Document),
        users=count(User),
        by_module=by_module,
    )
