"""LIVE tests: these call the real Gemini API and need a real key.

    cd backend
    # put GEMINI_API_KEY in backend/.env, or:  export GEMINI_API_KEY=...
    pytest tests/test_gemini_live.py -v -s

They are skipped automatically when no key is available. Nothing is mocked."""
import os
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from app.core.config import Settings
from app.services.gemini_service import GeminiService
from app.services.image_service import prepare_for_model

_ENV = Path(__file__).resolve().parents[1] / ".env"
_key = os.environ.get("GEMINI_API_KEY") or (
    next((l.split("=", 1)[1].strip() for l in _ENV.read_text().splitlines()
          if l.startswith("GEMINI_API_KEY=")), "") if _ENV.exists() else "")

pytestmark = pytest.mark.skipif(not _key, reason="No GEMINI_API_KEY available - live tests skipped")


def _service() -> GeminiService:
    # Reads model/mode/timeouts from backend/.env like the real app does.
    s = Settings()
    if not s.gemini_key:
        s = Settings(gemini_api_key=_key)
    return GeminiService(s)


def _sign(text: str, colour) -> bytes:
    img = Image.new("RGB", (480, 240), colour)
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, 460, 220], outline="white", width=6)
    d.text((60, 100), text, fill="white")
    buf = BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def test_live_text_only():
    r = _service().generate_text("Reply with exactly one word: the capital of France.")
    print("\nTEXT ->", r.text, r.usage, f"{r.latency_ms} ms")
    assert "paris" in r.text.lower()


def test_live_single_image():
    img = prepare_for_model(_sign("LIBRARY - OPEN 9 TO 5", (20, 60, 140)), "sign.png")
    r = _service().generate_with_images("What text is written in this image? Answer briefly.", [img])
    print("\nSINGLE IMAGE ->", r.text, r.usage, f"{r.latency_ms} ms")
    assert "library" in r.text.lower()


def test_live_multi_image():
    a = prepare_for_model(_sign("ROOM A", (150, 30, 30)), "a.png")
    b = prepare_for_model(_sign("ROOM B", (30, 120, 40)), "b.png")
    r = _service().generate_with_images(
        "Two images follow (Image 1, Image 2). What text is on each? Name the background colour of each.", [a, b])
    print("\nMULTI IMAGE ->", r.text, r.usage, f"{r.latency_ms} ms")
    t = r.text.lower()
    assert "room a" in t and "room b" in t


def test_live_structured_json():
    from app.schemas.gemini import ImageAnswer

    img = prepare_for_model(_sign("EXAM HALL 3", (60, 60, 60)), "hall.png")
    r = _service().generate_json("Describe this image.", ImageAnswer, images=[img])
    print("\nJSON ->", r.data)
    assert isinstance(r.data, ImageAnswer) and r.data.answer
