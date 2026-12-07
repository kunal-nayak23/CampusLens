from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models._common import utcnow


class ProcessingHistory(Base):
    """One user submission to one module (with one or more uploaded images)."""

    __tablename__ = "processing_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    module: Mapped[str] = mapped_column(String(32), index=True)  # visual_qa|digest|dot_connector
    # awaiting_ai: stored, not yet analysed | completed | failed
    status: Mapped[str] = mapped_column(String(32), default="awaiting_ai", index=True)
    note: Mapped[str] = mapped_column(Text, default="")  # question / instructions
    options: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # filled by AI phases
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    uploads: Mapped[list["Upload"]] = relationship(  # noqa: F821
        back_populates="history",
        cascade="all, delete-orphan",
        order_by="Upload.position",
    )
