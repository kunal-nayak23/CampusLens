"""Offline tests: no network, no API key. They check the pieces around the model call
(request shape, image preparation, error mapping, endpoint validation).
They do NOT prove Gemini answers - see test_gemini_live.py for that."""
from io import BytesIO

import httpx
import pytest
from PIL import Image

from app.core.config import Settings
from app.core.errors import AppError
from app.services.gemini_service import GeminiError, GeminiService, classify_error
from app.services.image_service import MODEL_MAX_SIDE, prepare_for_model
from tests.conftest import make_image


def svc(**kw) -> GeminiService:
    base = dict(gemini_api_key="test-key-not-real", gemini_model="gemini-3.8-flash")
    base.update(kw)
    return GeminiService(Settings(_env_file=None, **base))


def prepared(n=1):
    return [prepare_for_model(make_image("PNG", (64, 48)), f"i{k}.png") for k in range(n)]


# ---------- request shapes are valid for the real SDK models ----------
def test_interactions_body_valid_for_sdk_text_single_multi_json():
    from google.genai._gaos.types.interactions.createmodelinteraction import CreateModelInteraction

    s = svc()
    schema = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}
    for imgs, js in [([], None), (prepared(1), None), (prepared(3), None), (prepared(2), schema)]:
        body = s.build_interactions_body("What is this?", imgs, "be careful", js)
        CreateModelInteraction.model_validate(body)  # raises if the shape is wrong
        assert body["store"] is False
        assert sum(1 for c in body["input"] if c["type"] == "image") == len(imgs)
        assert ("response_format" in body) == (js is not None)
        assert body["generation_config"]["thinking_level"] == "low"
        assert "temperature" not in body["generation_config"]  # ignored/deprecated on new models


def test_generate_content_args_valid_for_sdk():
    s = svc(gemini_api_mode="generate_content")
    schema = {"type": "object", "properties": {"a": {"type": "string"}}}
    args = s.build_generate_content_args("hi", prepared(2), "sys", schema)
    assert args["model"] == "gemini-3.8-flash" and len(args["contents"]) == 3
    assert args["config"].response_mime_type == "application/json"


def test_thinking_level_can_be_disabled():
    body = svc(gemini_thinking_level="").build_interactions_body("x", [], None, None)
    assert "thinking_level" not in body["generation_config"]


# ---------- configuration guards ----------
def test_not_configured_message():
    with pytest.raises(GeminiError) as e:
        GeminiService(Settings(_env_file=None, gemini_api_key="")).generate_text("hi")
    assert e.value.code == "gemini_not_configured" and e.value.status_code == 503


def test_bad_mode_and_thinking_level_rejected():
    with pytest.raises(GeminiError) as e:
        svc(gemini_api_mode="soap").generate_text("hi")
    assert e.value.code == "gemini_bad_config"
    with pytest.raises(GeminiError) as e:
        svc(gemini_thinking_level="minimal").generate_text("hi")
    assert e.value.code == "gemini_bad_config"


def test_empty_prompt_and_missing_images():
    with pytest.raises(GeminiError) as e:
        svc().generate_text("   ")
    assert e.value.code == "empty_prompt"
    with pytest.raises(GeminiError) as e:
        svc().generate_with_images("hi", [])
    assert e.value.code == "no_images"


# ---------- image preparation ----------
def test_prepare_rejects_garbage_and_unsupported():
    with pytest.raises(AppError) as e:
        prepare_for_model(b"definitely not an image", "x.png")
    assert e.value.code == "invalid_image"
    with pytest.raises(AppError) as e:
        prepare_for_model(make_image("GIF"), "x.gif")
    assert e.value.code == "unsupported_image_type"


def test_prepare_downsizes_large_images_and_keeps_png_for_png():
    big = make_image("PNG", (4000, 3000))
    p = prepare_for_model(big, "big.png")
    assert max(p.width, p.height) == MODEL_MAX_SIDE and p.mime_type == "image/png"
    assert len(p.data) <= len(big)


def test_prepare_strips_exif_and_converts_webp_to_jpeg():
    img = Image.new("RGB", (100, 80), (10, 200, 10))
    exif = Image.Exif()
    exif[0x010F] = "SecretCameraMaker"
    buf = BytesIO()
    img.save(buf, "JPEG", exif=exif)
    assert b"SecretCameraMaker" in buf.getvalue()
    out = prepare_for_model(buf.getvalue(), "p.jpg")
    assert b"SecretCameraMaker" not in out.data and out.mime_type == "image/jpeg"
    w = prepare_for_model(make_image("WEBP"), "w.webp")
    assert w.mime_type == "image/jpeg"


# ---------- error mapping ----------
class FakeHTTPError(Exception):
    def __init__(self, status, message="boom"):
        super().__init__(message)
        self.status_code = status
        self.message = message


@pytest.mark.parametrize("exc,code,http", [
    (FakeHTTPError(401, "API key not valid"), "gemini_auth_error", 502),
    (FakeHTTPError(403), "gemini_auth_error", 502),
    (FakeHTTPError(404), "gemini_model_not_found", 502),
    (FakeHTTPError(429), "gemini_rate_limited", 429),
    (FakeHTTPError(400, "bad"), "gemini_bad_request", 502),
    (FakeHTTPError(503), "gemini_unavailable", 503),
    (httpx.ReadTimeout("slow"), "gemini_timeout", 504),
    (httpx.ConnectError("no route"), "gemini_network_error", 503),
])
def test_classify_error(exc, code, http):
    err = classify_error(exc, key="k", model="m")
    assert err.code == code and err.status_code == http


def test_classify_error_handles_foreign_and_wrapped_connect_errors():
    # Different HTTP libraries define their own "ConnectError"; also errors wrapped via `raise ... from`.
    ConnectError = type("ConnectError", (Exception,), {})
    assert classify_error(ConnectError("dns")).code == "gemini_network_error"
    try:
        try:
            raise ConnectError("inner")
        except Exception as inner:
            raise RuntimeError("sdk wrapper") from inner
    except RuntimeError as outer:
        assert classify_error(outer).code == "gemini_network_error"


def test_error_messages_never_contain_the_key():
    secret = "AIzaSyA1234567890abcdefghijklmnopqrstuv"
    err = classify_error(FakeHTTPError(400, f"bad key {secret} in request"), key=secret)
    assert secret not in err.message and "redacted" in err.message


# ---------- endpoints ----------
def test_status_endpoint_has_no_key(client):
    r = client.get("/api/gemini/status")
    assert r.status_code == 200
    body = r.json()
    assert body["model"] == "gemini-3.8-flash" and body["configured"] is False
    assert "key" not in " ".join(body.keys()).replace("api_mode", "")


def test_test_endpoint_without_key_is_a_clear_503(client):
    r = client.post("/api/gemini/test", data={"question": "hello"})
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "gemini_not_configured"


def test_test_endpoint_validates_before_calling_gemini(client, png):
    assert client.post("/api/gemini/test", data={"question": "  "}).status_code == 422
    bad = client.post("/api/gemini/test", data={"question": "what?"},
                      files=[("files", ("x.png", b"not an image", "image/png"))])
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_image"
    gif = client.post("/api/gemini/test", data={"question": "what?"},
                      files=[("files", ("x.gif", make_image("GIF"), "image/gif"))])
    assert gif.status_code == 415
