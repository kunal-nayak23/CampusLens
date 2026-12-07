"""Small developer endpoints to verify the Gemini integration end to end.

These call the real Gemini API; nothing is simulated. Uploaded test images are
processed in memory only (not saved to disk or the database)."""
from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.schemas.gemini import GeminiStatus, GeminiTestResponse, GeminiUsage, ImageAnswer, TextAnswer
from app.services.gemini_service import GeminiService, get_gemini_service
from app.services.image_service import prepare_for_model
from app.services.upload_service import MAX_NOTE_CHARS, _read_limited

router = APIRouter(prefix="/gemini", tags=["gemini"])

SYSTEM_INSTRUCTION = (
    "You are CampusLens, a careful assistant that answers questions about campus photos and text. "
    "Only describe what is actually visible or stated. If something is unclear or not visible, say so "
    "instead of guessing. Do not identify real people from their faces."
)


@router.get("/status", response_model=GeminiStatus)
def gemini_status(settings: Settings = Depends(get_settings)):
    """Configuration only (no network call, no key). Tells the UI if Gemini is set up."""
    return GeminiStatus(
        configured=settings.gemini_configured,
        model=settings.gemini_model,
        api_mode=settings.gemini_api_mode,
        timeout_seconds=settings.gemini_timeout_seconds,
        max_output_tokens=settings.gemini_max_output_tokens,
        thinking_level=settings.gemini_thinking_level,
        max_images=settings.max_files_per_request,
    )


@router.post("/test", response_model=GeminiTestResponse)
async def gemini_test(
    question: str = Form(...),
    files: list[UploadFile] = File(default=[]),
    structured: bool = Form(False),
    settings: Settings = Depends(get_settings),
    gemini: GeminiService = Depends(get_gemini_service),
):
    """Text only (no files), single image (1 file) or multi-image (2+ files) request.
    Set `structured=true` to get a schema-constrained JSON answer."""
    question = (question or "").strip()
    if not question:
        raise AppError(422, "question_required", "Please type a question.")
    if len(question) > MAX_NOTE_CHARS:
        raise AppError(422, "note_too_long", f"The question must be at most {MAX_NOTE_CHARS} characters.")
    files = [f for f in files if f.filename]
    if len(files) > settings.max_files_per_request:
        raise AppError(422, "too_many_files", f"At most {settings.max_files_per_request} images are allowed.")

    # Validate + normalise every image before spending an API call.
    images = []
    for f in files:
        data = await _read_limited(f, settings.max_upload_bytes)
        images.append(prepare_for_model(data, f.filename or "image"))

    if len(images) > 1:
        prompt = (f"You are given {len(images)} images, in the order they were attached "
                  f"(Image 1 ... Image {len(images)}). Answer the question using all of them, and "
                  f"say which image supports each point.\n\nQuestion: {question}")
    else:
        prompt = question

    def run():
        if structured:
            schema = ImageAnswer if images else TextAnswer
            return gemini.generate_json(prompt, schema, images=images, system_instruction=SYSTEM_INSTRUCTION)
        if images:
            return gemini.generate_with_images(prompt, images, system_instruction=SYSTEM_INSTRUCTION)
        return gemini.generate_text(prompt, system_instruction=SYSTEM_INSTRUCTION)

    result = await run_in_threadpool(run)  # SDK call is blocking -> keep the event loop free

    data = result.data.model_dump() if hasattr(result.data, "model_dump") else result.data
    return GeminiTestResponse(
        request_type="text_only" if not images else "single_image" if len(images) == 1 else "multi_image",
        image_count=len(images),
        structured=structured,
        answer=result.text,
        data=data,
        model=result.model,
        api_mode=result.api_mode,
        latency_ms=result.latency_ms,
        usage=GeminiUsage(**result.usage),
    )
