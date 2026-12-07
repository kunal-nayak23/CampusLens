"""Reusable Gemini service (official Google Gen AI SDK: `google-genai`).

One place for everything Gemini-related, so every module (Visual Q&A, Digest,
Dot-Connector) calls the model the same way:

    gemini = get_gemini_service()
    gemini.generate_text("...")                               # text only
    gemini.generate_with_images("...", [img])                 # one image + text
    gemini.generate_with_images("...", [img1, img2, img3])    # several images + text
    gemini.generate_json("...", MyPydanticModel, images=[..]) # structured JSON

Two API modes (GEMINI_API_MODE):
  interactions      Google's current recommended API (default since June 2026)
  generate_content  the older API, which Google still fully supports

Privacy rules implemented here:
  * the API key is read only from backend settings and is never logged or returned
  * images / prompts are never logged (only counts, sizes, timings and token usage)
  * Interactions requests use store=False so Google does not keep the interaction
  * error text from upstream is redacted and truncated before reaching the client
"""
from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.services.image_service import MODEL_MAX_TOTAL_BYTES, PreparedImage

logger = logging.getLogger("campuslens.gemini")

VALID_MODES = ("interactions", "generate_content")
VALID_THINKING = ("low", "medium", "high")
_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")


class GeminiError(AppError):
    """A Gemini failure with a user-readable message (JSON error shape via AppError)."""


@dataclass
class GeminiResult:
    text: str
    model: str
    api_mode: str
    latency_ms: int
    usage: dict[str, int | None] = field(default_factory=dict)
    data: Any = None  # parsed JSON for structured requests


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------
def _redact(message: str, key: str = "") -> str:
    message = _KEY_PATTERN.sub("[redacted-key]", message or "")
    if key:
        message = message.replace(key, "[redacted-key]")
    message = " ".join(message.split())
    return message[:300]


def _status_of(exc: BaseException) -> int | None:
    for attr in ("status_code", "code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    return None


def _chain(exc: BaseException):
    """The exception plus anything it wraps (SDKs often wrap httpx/httpcore errors)."""
    seen, cur = [], exc
    while cur is not None and cur not in seen and len(seen) < 6:
        seen.append(cur)
        cur = cur.__cause__ or cur.__context__
    return seen


def classify_error(exc: BaseException, key: str = "", model: str = "") -> GeminiError:
    """Turn any SDK / network exception into a clear, safe GeminiError."""
    chain = _chain(exc)
    names = " ".join(type(e).__name__ for e in chain)
    status = next((s for s in (_status_of(e) for e in chain) if s is not None), None)
    detail = _redact(getattr(exc, "message", None) or str(exc), key)

    if any(isinstance(e, (httpx.TimeoutException, TimeoutError)) for e in chain) or "Timeout" in names:
        return GeminiError(504, "gemini_timeout",
                           "Gemini did not answer in time. Try again, use fewer or smaller images, "
                           "or increase GEMINI_TIMEOUT_SECONDS.")
    if status in (401, 403) or "Authentication" in names or "PermissionDenied" in names:
        return GeminiError(502, "gemini_auth_error",
                           "Gemini rejected the API key or the key has no access to this model. "
                           "Check GEMINI_API_KEY in backend/.env and that the Gemini API is enabled "
                           f"for it. Upstream said: {detail}")
    if status == 404 or "NotFound" in names:
        return GeminiError(502, "gemini_model_not_found",
                           f"Model '{model}' was not found. Set GEMINI_MODEL to a currently available "
                           "model from the official Gemini API models page.")
    if status == 429 or "RateLimit" in names:
        return GeminiError(429, "gemini_rate_limited",
                           "Gemini rate limit or quota reached. Wait a minute and retry, or check your "
                           "plan/quota in Google AI Studio.")
    if status in (400, 422) or "BadRequest" in names or "UnprocessableEntity" in names:
        return GeminiError(502, "gemini_bad_request",
                           f"Gemini could not process this request: {detail}")
    if status is not None and status >= 500:
        return GeminiError(503, "gemini_unavailable",
                           "Gemini is temporarily unavailable. Please retry shortly.")
    if (any(isinstance(e, (httpx.TransportError, ConnectionError, OSError)) for e in chain)
            or any(w in names for w in ("Connect", "Network", "Transport", "DNS", "Resolution"))):
        return GeminiError(503, "gemini_network_error",
                           "Could not reach the Gemini API from the server. Check the internet "
                           "connection, firewall or proxy settings.")
    logger.error("Unclassified Gemini failure: %s", names)
    return GeminiError(502, "gemini_error", f"Unexpected Gemini error ({type(exc).__name__}): {detail}")


def _is_transient(err: GeminiError) -> bool:
    return err.code in {"gemini_timeout", "gemini_rate_limited", "gemini_unavailable", "gemini_network_error"}


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------
class GeminiService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._client = None

    # -- configuration ------------------------------------------------------
    @property
    def model(self) -> str:
        return self.settings.gemini_model.strip()

    @property
    def api_mode(self) -> str:
        return self.settings.gemini_api_mode.strip().lower()

    def _require_ready(self) -> None:
        if not self.settings.gemini_configured:
            raise GeminiError(503, "gemini_not_configured",
                              "The Gemini API key is not set. Add GEMINI_API_KEY to backend/.env "
                              "and restart the backend.")
        if not self.model:
            raise GeminiError(503, "gemini_model_missing", "GEMINI_MODEL is empty. Set it in backend/.env.")
        if self.api_mode not in VALID_MODES:
            raise GeminiError(503, "gemini_bad_config",
                              f"GEMINI_API_MODE must be one of {', '.join(VALID_MODES)}.")
        level = self.settings.gemini_thinking_level.strip().lower()
        if level and level not in VALID_THINKING:
            raise GeminiError(503, "gemini_bad_config",
                              f"GEMINI_THINKING_LEVEL must be one of {', '.join(VALID_THINKING)} (or empty).")

    def _get_client(self):
        if self._client is None:
            from google import genai  # imported lazily so the app starts without the SDK key
            from google.genai import types

            self._client = genai.Client(
                api_key=self.settings.gemini_key,
                http_options=types.HttpOptions(timeout=int(self.settings.gemini_timeout_seconds * 1000)),
            )
        return self._client

    # -- public API ---------------------------------------------------------
    def generate_text(self, prompt: str, *, system_instruction: str | None = None) -> GeminiResult:
        return self._generate(prompt, [], system_instruction, None)

    def generate_with_images(
        self, prompt: str, images: list[PreparedImage], *, system_instruction: str | None = None
    ) -> GeminiResult:
        if not images:
            raise GeminiError(422, "no_images", "At least one image is required for an image request.")
        return self._generate(prompt, images, system_instruction, None)

    def generate_json(
        self,
        prompt: str,
        schema: type[BaseModel] | dict,
        *,
        images: list[PreparedImage] | None = None,
        system_instruction: str | None = None,
    ) -> GeminiResult:
        """Structured output: the model is constrained to a JSON schema.
        Pass a Pydantic model class to also get a validated instance in `result.data`."""
        json_schema = schema.model_json_schema() if isinstance(schema, type) else schema
        result = self._generate(prompt, images or [], system_instruction, json_schema)
        try:
            parsed = json.loads(_strip_fences(result.text))
        except json.JSONDecodeError:
            raise GeminiError(502, "gemini_invalid_json",
                              "Gemini returned text that is not valid JSON. Please try again.")
        if isinstance(schema, type):
            try:
                parsed = schema.model_validate(parsed)
            except ValidationError as e:
                raise GeminiError(502, "gemini_schema_mismatch",
                                  f"Gemini's JSON did not match the expected structure ({len(e.errors())} problems).")
        result.data = parsed
        return result

    # -- request building (pure functions, unit-tested without network) -----
    def build_interactions_body(self, prompt, images, system_instruction, json_schema) -> dict:
        s = self.settings
        content: list[dict] = [{"type": "text", "text": prompt}]
        import base64

        for img in images:
            content.append({"type": "image", "mime_type": img.mime_type,
                            "data": base64.b64encode(img.data).decode("ascii")})
        gen_cfg: dict[str, Any] = {"max_output_tokens": s.gemini_max_output_tokens}
        level = s.gemini_thinking_level.strip().lower()
        if level:
            gen_cfg["thinking_level"] = level
        body: dict[str, Any] = {
            "model": self.model,
            "input": content,
            "generation_config": gen_cfg,
            "store": False,  # do not keep campus photos in Google's interaction store
        }
        if system_instruction:
            body["system_instruction"] = system_instruction
        if json_schema is not None:
            body["response_format"] = {"type": "text", "mime_type": "application/json", "schema": json_schema}
        return body

    def build_generate_content_args(self, prompt, images, system_instruction, json_schema) -> dict:
        from google.genai import types

        s = self.settings
        parts: list[Any] = [prompt] + [types.Part.from_bytes(data=i.data, mime_type=i.mime_type) for i in images]
        cfg: dict[str, Any] = {"max_output_tokens": s.gemini_max_output_tokens}
        level = s.gemini_thinking_level.strip().lower()
        if level:
            cfg["thinking_config"] = types.ThinkingConfig(thinking_level=level)
        if system_instruction:
            cfg["system_instruction"] = system_instruction
        if json_schema is not None:
            cfg["response_mime_type"] = "application/json"
            cfg["response_json_schema"] = json_schema
        return {"model": self.model, "contents": parts, "config": types.GenerateContentConfig(**cfg)}

    # -- execution ----------------------------------------------------------
    def _generate(self, prompt, images, system_instruction, json_schema) -> GeminiResult:
        self._require_ready()
        if not prompt or not prompt.strip():
            raise GeminiError(422, "empty_prompt", "The prompt is empty.")
        total = sum(len(i.data) for i in images)
        if total > MODEL_MAX_TOTAL_BYTES:
            raise GeminiError(413, "request_too_large",
                              "The images together are too large to send. Use fewer or smaller images.")

        attempts = 1 + max(0, self.settings.gemini_max_retries)
        started = time.monotonic()
        last: GeminiError | None = None
        for attempt in range(1, attempts + 1):
            try:
                text, usage = self._call_once(prompt, images, system_instruction, json_schema)
                latency = int((time.monotonic() - started) * 1000)
                logger.info("gemini ok mode=%s model=%s images=%d bytes=%d prompt_chars=%d "
                            "structured=%s latency_ms=%d usage=%s attempt=%d",
                            self.api_mode, self.model, len(images), total, len(prompt),
                            json_schema is not None, latency, usage, attempt)
                return GeminiResult(text=text, model=self.model, api_mode=self.api_mode,
                                    latency_ms=latency, usage=usage)
            except GeminiError as e:
                last = e
            except Exception as e:  # SDK / network errors
                last = classify_error(e, self.settings.gemini_key, self.model)
            logger.warning("gemini failed code=%s attempt=%d/%d", last.code, attempt, attempts)
            if attempt < attempts and _is_transient(last):
                time.sleep(1.5 * attempt)
                continue
            break
        raise last  # type: ignore[misc]

    def _call_once(self, prompt, images, system_instruction, json_schema) -> tuple[str, dict]:
        client = self._get_client()
        timeout = self.settings.gemini_timeout_seconds
        if self.api_mode == "interactions":
            body = self.build_interactions_body(prompt, images, system_instruction, json_schema)
            interaction = client.interactions.create(timeout=timeout, **body)
            status = getattr(interaction, "status", None)
            text = (getattr(interaction, "output_text", None) or "").strip()
            if status not in (None, "completed", "incomplete") or (status == "incomplete" and not text):
                errs = getattr(interaction, "errors", None)
                raise GeminiError(502, "gemini_failed",
                                  f"Gemini did not complete the request (status: {status})."
                                  + (f" {_redact(str(errs), self.settings.gemini_key)}" if errs else ""))
            if not text:
                raise GeminiError(502, "gemini_empty_response", "Gemini returned an empty answer.")
            if status == "incomplete":
                raise GeminiError(502, "gemini_truncated",
                                  "The answer was cut off at the output limit. Increase "
                                  "GEMINI_MAX_OUTPUT_TOKENS or ask for a shorter answer.")
            u = getattr(interaction, "usage", None)
            usage = {"input_tokens": getattr(u, "total_input_tokens", None),
                     "output_tokens": getattr(u, "total_output_tokens", None),
                     "thought_tokens": getattr(u, "total_thought_tokens", None),
                     "total_tokens": getattr(u, "total_tokens", None)}
            return text, usage

        args = self.build_generate_content_args(prompt, images, system_instruction, json_schema)
        response = client.models.generate_content(**args)
        feedback = getattr(response, "prompt_feedback", None)
        block = getattr(feedback, "block_reason", None)
        if block:
            raise GeminiError(422, "gemini_blocked",
                              f"Gemini blocked this request ({getattr(block, 'name', block)}). "
                              "Try a different image or question.")
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            cands = getattr(response, "candidates", None) or []
            reason = getattr(getattr(cands[0], "finish_reason", None), "name", None) if cands else None
            raise GeminiError(502, "gemini_empty_response",
                              "Gemini returned no answer" + (f" (finish reason: {reason})." if reason else "."))
        um = getattr(response, "usage_metadata", None)
        usage = {"input_tokens": getattr(um, "prompt_token_count", None),
                 "output_tokens": getattr(um, "candidates_token_count", None),
                 "thought_tokens": getattr(um, "thoughts_token_count", None),
                 "total_tokens": getattr(um, "total_token_count", None)}
        return text, usage


def _strip_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    return t.strip()


@lru_cache
def get_gemini_service() -> GeminiService:
    return GeminiService(get_settings())
