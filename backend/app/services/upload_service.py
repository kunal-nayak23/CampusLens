"""Validate + persist uploaded images and create a history record."""
import hashlib
import json
import logging
import re
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.models import ProcessingHistory, Upload
from app.schemas.common import HistoryStatus, Module
from app.services.image_service import inspect_image

logger = logging.getLogger("campuslens")

MAX_NOTE_CHARS = 2000
MAX_LABEL_CHARS = 64


async def _read_limited(file: UploadFile, max_bytes: int) -> bytes:
    chunks, total = [], 0
    while chunk := await file.read(1024 * 1024):
        total += len(chunk)
        if total > max_bytes:
            raise AppError(
                413,
                "file_too_large",
                f"'{file.filename}' is larger than the {max_bytes // (1024 * 1024)} MB limit.",
            )
        chunks.append(chunk)
    if total == 0:
        raise AppError(422, "empty_file", f"'{file.filename}' is empty.")
    return b"".join(chunks)


def _clean_name(name: str | None) -> str:
    name = Path(name or "image").name  # drop any path components
    name = re.sub(r"[^\w.\- ]", "_", name).strip() or "image"
    return name[:200]


def _parse_json_field(raw: str, field: str, expected: type):
    if not raw:
        return None
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        raise AppError(422, "invalid_field", f"'{field}' must be valid JSON.")
    if not isinstance(value, expected):
        raise AppError(422, "invalid_field", f"'{field}' has the wrong shape.")
    return value


def _check_module_rules(module: Module, count: int, note: str) -> None:
    if module == Module.visual_qa:
        if count != 1:
            raise AppError(422, "wrong_image_count", "Visual Q&A needs exactly one photo.")
        if not note:
            raise AppError(422, "question_required", "Please type a question about the photo.")
    elif module == Module.digest:
        if count != 1:
            raise AppError(422, "wrong_image_count", "Instant Campus Digest needs exactly one image.")
    elif module == Module.dot_connector:
        if count < 2:
            raise AppError(422, "wrong_image_count", "Dot-Connector needs at least two images.")


async def create_submission(
    db: Session,
    settings: Settings,
    module: Module,
    files: list[UploadFile],
    note: str,
    labels_raw: str,
    options_raw: str,
) -> ProcessingHistory:
    note = (note or "").strip()
    if len(note) > MAX_NOTE_CHARS:
        raise AppError(422, "note_too_long", f"Text must be at most {MAX_NOTE_CHARS} characters.")
    if not files:
        raise AppError(422, "no_files", "Please attach at least one image.")
    if len(files) > settings.max_files_per_request:
        raise AppError(
            422, "too_many_files", f"At most {settings.max_files_per_request} images per request."
        )

    _check_module_rules(module, len(files), note)

    labels = _parse_json_field(labels_raw, "labels", list) or []
    options = _parse_json_field(options_raw, "options", dict)

    # 1) Validate everything first so a bad file never leaves partial data behind.
    prepared = []
    for idx, f in enumerate(files):
        data = await _read_limited(f, settings.max_upload_bytes)
        info = inspect_image(data, f.filename or "file")
        label = str(labels[idx])[:MAX_LABEL_CHARS] if idx < len(labels) else ""
        prepared.append((f, data, info, label))

    # 2) Write files, then 3) commit rows. Roll the files back if the DB fails.
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    try:
        history = ProcessingHistory(
            module=module.value,
            status=HistoryStatus.awaiting_ai.value,
            note=note,
            options=options,
        )
        for idx, (f, data, info, label) in enumerate(prepared):
            upload_id = str(uuid.uuid4())
            stored = f"{upload_id}{info.extension}"
            path = settings.upload_path / stored
            path.write_bytes(data)
            written.append(path)
            history.uploads.append(
                Upload(
                    id=upload_id,
                    position=idx,
                    label=label,
                    original_filename=_clean_name(f.filename),
                    stored_filename=stored,
                    mime_type=info.mime_type,
                    size_bytes=len(data),
                    width=info.width,
                    height=info.height,
                    sha256=hashlib.sha256(data).hexdigest(),
                )
            )
        db.add(history)
        db.commit()
        db.refresh(history)
        return history
    except Exception:
        db.rollback()
        for p in written:
            p.unlink(missing_ok=True)
        raise


def delete_history(db: Session, settings: Settings, history: ProcessingHistory) -> None:
    paths = [settings.upload_path / u.stored_filename for u in history.uploads]
    db.delete(history)
    db.commit()
    for p in paths:
        try:
            p.unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not delete file %s", p)
