"""Reading PNG, JPEG and WebP images for Clairic's inline base64 input."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import TypeAlias, TypedDict

ImageInput: TypeAlias = bytes | Path | str

_MAX_IMAGE_BYTES = 4 * 1024 * 1024
_MAX_BASE64_LENGTH = 4 * ((_MAX_IMAGE_BYTES + 2) // 3)


class EncodedImage(TypedDict):
    """An inline image with its media type and base64-encoded contents."""

    content_type: str
    base64: str


def encode_image(image: ImageInput) -> EncodedImage:
    """Return an inline image, identifying the format by its file signature."""

    declared_type = None
    if isinstance(image, Path):
        with image.open("rb") as file:
            data = file.read(_MAX_IMAGE_BYTES + 1)
    elif isinstance(image, str):
        declared_type, data = _decode_data_url(image)
    else:
        data = image

    if len(data) > _MAX_IMAGE_BYTES:
        raise ValueError("Each image must be at most 4 MiB")
    content_type = _image_type(data)
    if declared_type is not None and declared_type != content_type:
        raise ValueError("Image data URL media type does not match the image contents")
    return {"content_type": content_type, "base64": base64.b64encode(data).decode("ascii")}


def _image_type(data: bytes) -> str:
    """Identify a supported image by its file header."""

    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    raise ValueError("Expected a PNG, JPEG or WebP image")


def _decode_data_url(url: str) -> tuple[str, bytes]:
    """Read an inline base64 image without fetching URLs or treating strings as paths."""

    if url[:5].lower() != "data:":
        raise ValueError("Use a base64 image data URL or a Path. Remote URLs are not supported")
    header, separator, payload = url.partition(",")
    if not separator or not header.lower().endswith(";base64"):
        raise ValueError("Expected a base64 image data URL")
    if len(payload) > _MAX_BASE64_LENGTH:
        raise ValueError("Each image must be at most 4 MiB")
    try:
        data = base64.b64decode(payload, validate=True)
    except ValueError as error:
        raise ValueError("Invalid base64 in image data URL") from error
    return header[5:].partition(";")[0].lower(), data
