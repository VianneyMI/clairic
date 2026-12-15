"""Inline images, image-only requests and limits checked before sending."""

import base64
import datetime as dt
import json
from pathlib import Path

import pytest
from helpers import Receipt, Recorder, make_async_client, make_client, receipt_image
from recorded import load

# One black pixel in each format.
JPEG = (
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAMCAgICAgMCAgIDAwMDBAYEBAQEBAgGBgUGCQgKCgkICQkKDA8M"
    "CgsOCwkJDRENDg8QEBEQCgwSExIQEw8QEBD/wAALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAACf/E"
    "ABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AKp//2Q=="
)
WEBP = "UklGRiQAAABXRUJQVlA4IBgAAAAwAQCdASoBAAEAAgA0JaQAA3AA/vv9UAA="
MIB = 1024 * 1024


def test_image_only_request_matches_recording() -> None:
    recorder = Recorder("receipt")
    result = make_client(recorder).extract("", Receipt, images=[receipt_image()])

    (request,) = recorder.requests
    assert json.loads(request.content) == load("receipt")["request"]
    assert result.data.total.value == 42.5
    assert result.usage.image_tokens == 90
    assert result.usage.input_tokens == 193


@pytest.mark.anyio
async def test_mixed_images_and_text_preserve_order(tmp_path: Path) -> None:
    path = tmp_path / "scan"
    path.write_bytes(base64.b64decode(JPEG))
    recorder = Recorder("receipt")
    async with make_async_client(recorder) as client:
        await client.extract(
            "Original and copies",
            Receipt,
            images=[path, f"data:image/webp;base64,{WEBP}", receipt_image()],
            reference_date=dt.date(2026, 12, 1),
        )

    (request,) = recorder.requests
    body = json.loads(request.content)
    assert body["state"] == "Original and copies"
    assert body["reference_date"] == "2026-12-01"
    assert body["images"] == [
        {"content_type": "image/jpeg", "base64": JPEG},
        {"content_type": "image/webp", "base64": WEBP},
        {"content_type": "image/png", "base64": base64.b64encode(receipt_image()).decode()},
    ]


def test_empty_images_are_omitted_and_still_require_text() -> None:
    recorder = Recorder("receipt")
    client = make_client(recorder)
    with pytest.raises(ValueError, match="state"):
        client.extract("", Receipt, images=[])
    client.extract("Total 42.50", Receipt, images=[])

    (request,) = recorder.requests
    assert "images" not in json.loads(request.content)


@pytest.mark.parametrize(
    ("image", "message"),
    [
        ("https://example.com/image.jpg", "Remote URLs"),
        ("data:image/png,abc", "base64"),
        ("data:image/png;base64,%%%", "base64"),
        (f"data:image/png;base64,{JPEG}", "media type"),
        (b"GIF89a", "PNG, JPEG or WebP"),
        (b"", "PNG, JPEG or WebP"),
    ],
)
def test_invalid_image_fails_before_sending(image: bytes | str, message: str) -> None:
    recorder = Recorder("receipt")
    with pytest.raises(ValueError, match=message):
        make_client(recorder).extract("Text", Receipt, images=[image])
    assert recorder.requests == []


def test_image_count_is_checked_before_reading_files(tmp_path: Path) -> None:
    recorder = Recorder("receipt")
    client = make_client(recorder)
    with pytest.raises(ValueError, match="32 images"):
        client.extract("", Receipt, images=[tmp_path / "missing"] * 33)
    client.extract("", Receipt, images=[receipt_image()] * 32)

    (request,) = recorder.requests
    assert len(json.loads(request.content)["images"]) == 32


def test_image_limit_is_on_decoded_bytes_for_each_input(tmp_path: Path) -> None:
    recorder = Recorder("receipt")
    client = make_client(recorder)
    oversized = receipt_image().ljust(4 * MIB + 1, b"\0")
    path = tmp_path / "large.png"
    path.write_bytes(oversized)
    url = "data:image/png;base64," + base64.b64encode(oversized).decode()
    for image in (oversized, path, url):
        with pytest.raises(ValueError, match="4 MiB"):
            client.extract("", Receipt, images=[image])
    assert recorder.requests == []


def test_four_mib_per_image_without_an_eight_mib_total_limit() -> None:
    image = receipt_image().ljust(4 * MIB, b"\0")
    recorder = Recorder("receipt")
    client = make_client(recorder)
    client.extract("", Receipt, images=[image, image, receipt_image()])
    with pytest.raises(ValueError, match="16 MiB"):
        client.extract("", Receipt, images=[image] * 3)
    assert len(recorder.requests) == 1


def test_body_limit_counts_exact_encoded_bytes_including_text_and_fields() -> None:
    recorder = Recorder("receipt")
    client = make_client(recorder)
    images = [receipt_image()]
    client.extract("", Receipt, images=images)
    available = 16 * MIB - len(recorder.requests[0].content)
    state = "é" * (available // 2) + "x" * (available % 2)

    client.extract(state, Receipt, images=images)
    with pytest.raises(ValueError, match="16 MiB"):
        client.extract(state + "x", Receipt, images=images)
    assert len(recorder.requests) == 2
    assert len(recorder.requests[1].content) == 16 * MIB
