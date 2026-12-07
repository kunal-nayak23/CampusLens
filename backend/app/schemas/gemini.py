from typing import Any

from pydantic import BaseModel, Field


class GeminiStatus(BaseModel):
    configured: bool
    model: str
    api_mode: str
    timeout_seconds: float
    max_output_tokens: int
    thinking_level: str
    max_images: int


class GeminiUsage(BaseModel):
    input_tokens: int | None = None
    output_tokens: int | None = None
    thought_tokens: int | None = None
    total_tokens: int | None = None


class GeminiTestResponse(BaseModel):
    request_type: str  # text_only | single_image | multi_image
    image_count: int
    structured: bool
    answer: str  # raw model text (JSON text when structured)
    data: Any | None = None  # parsed JSON when structured
    model: str
    api_mode: str
    latency_ms: int
    usage: GeminiUsage = Field(default_factory=GeminiUsage)


# JSON shapes used by the structured-output demo
class TextAnswer(BaseModel):
    answer: str
    key_points: list[str]


class ImageAnswer(BaseModel):
    answer: str
    objects_seen: list[str]
    visible_text: list[str]
    confidence: str  # low | medium | high
