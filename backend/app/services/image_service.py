"""Image inspection with Pillow. Trusts file *content*, never the file name."""
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import ALLOWED_IMAGE_FORMATS, MAX_IMAGE_PIXELS
from app.core.errors import AppError

Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


@dataclass(frozen=True)
class ImageInfo:
    format: str
    mime_type: str
    extension: str
    width: int
    height: int


def inspect_image(data: bytes, filename: str = "file") -> ImageInfo:
    try:
        with Image.open(BytesIO(data)) as img:
            img.verify()  # checks structural integrity
        with Image.open(BytesIO(data)) as img:  # verify() invalidates the handle
            fmt = (img.format or "").upper()
            width, height = img.size
    except Image.DecompressionBombError:
        raise AppError(422, "image_too_large_pixels", f"'{filename}' has too many pixels.")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise AppError(
            422, "invalid_image", f"'{filename}' is not a valid or readable image file."
        )

    if fmt not in ALLOWED_IMAGE_FORMATS:
        raise AppError(
            415,
            "unsupported_image_type",
            f"'{filename}' is a {fmt or 'unknown'} file. Only JPEG, PNG and WebP are supported.",
        )
    if width < 16 or height < 16:
        raise AppError(422, "image_too_small", f"'{filename}' is too small to analyse.")

    mime, ext = ALLOWED_IMAGE_FORMATS[fmt]
    return ImageInfo(fmt, mime, ext, width, height)


# ---------------------------------------------------------------------------
# Preparing images for a vision-language model
# ---------------------------------------------------------------------------
MODEL_MAX_SIDE = 2048                       # longest side sent to the model (pixels)
MODEL_MAX_IMAGE_BYTES = 7 * 1024 * 1024     # per image, after re-encoding
MODEL_MAX_TOTAL_BYTES = 18 * 1024 * 1024    # whole request (inline data limit is ~20 MB)


@dataclass(frozen=True)
class PreparedImage:
    data: bytes
    mime_type: str
    width: int
    height: int
    original_bytes: int
    filename: str


def prepare_for_model(data: bytes, filename: str = "image") -> PreparedImage:
    """Validate, normalise and shrink an image before sending it to Gemini.

    - rejects invalid / unsupported files (same checks as uploads)
    - applies EXIF orientation, then re-encodes: this also strips EXIF/GPS metadata
    - downsizes very large images (fewer tokens, smaller request, faster)
    - keeps PNG for PNG/transparent sources (sharp text in screenshots/diagrams), else JPEG
    """
    info = inspect_image(data, filename)
    try:
        with Image.open(BytesIO(data)) as img:
            img = ImageOps.exif_transpose(img)
            has_alpha = img.mode in ("RGBA", "LA") or "transparency" in img.info
            keep_png = info.format == "PNG" or has_alpha
            img.thumbnail((MODEL_MAX_SIDE, MODEL_MAX_SIDE), Image.LANCZOS)
            width, height = img.size

            def encode(as_png: bool) -> bytes:
                buf = BytesIO()
                if as_png:
                    img.convert("RGBA" if has_alpha else "RGB").save(buf, "PNG", optimize=True)
                else:
                    img.convert("RGB").save(buf, "JPEG", quality=90, optimize=True)
                return buf.getvalue()

            out, mime = (encode(True), "image/png") if keep_png else (encode(False), "image/jpeg")
            if len(out) > MODEL_MAX_IMAGE_BYTES and mime == "image/png":
                out, mime = encode(False), "image/jpeg"  # last resort: smaller
    except Image.DecompressionBombError:
        raise AppError(422, "image_too_large_pixels", f"'{filename}' has too many pixels.")
    except (OSError, ValueError, SyntaxError):
        raise AppError(422, "invalid_image", f"'{filename}' could not be processed as an image.")

    if len(out) > MODEL_MAX_IMAGE_BYTES:
        raise AppError(413, "image_too_large", f"'{filename}' is still too large after resizing.")
    return PreparedImage(out, mime, width, height, len(data), filename)
