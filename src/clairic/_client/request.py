"""Building the Clairic request: credentials, endpoint, headers and body."""

from __future__ import annotations

import datetime as dt
import os
from collections.abc import Sequence
from typing import Literal, NotRequired, TypedDict

import httpx2

from clairic._client.images import EncodedImage, ImageInput, encode_image
from clairic._compile import FieldDefinition, compile_fields
from clairic._compile.type_systems import ExtractionModelType
from clairic._version import __version__
from clairic.errors import ClairicConfigurationError

DEFAULT_BASE_URL = "https://api.cloudflare.com/client/v4"
DEFAULT_TIMEOUT = 30.0
ACCOUNT_ID_VARIABLE = "CLOUDFLARE_ACCOUNT_ID"
API_TOKEN_VARIABLE = "CLOUDFLARE_API_TOKEN"


class ClairicRequest(TypedDict):
    """Body of a Clairic request.

    Attributes:
        model: Literal["clairic"]
            Workers AI model to run: always `clairic`.
        state: str
            Text to extract from.
        fields: dict[str, FieldDefinition]
            Definition of each field to extract, keyed by Clairic field name.
        images: NotRequired[list[EncodedImage]]
            Inline images that Clairic reads before the text.
        reference_date: NotRequired[str]
            ISO date that relative dates are resolved against; Clairic's default when absent.
    """

    model: Literal["clairic"]
    state: str
    fields: dict[str, FieldDefinition]
    images: NotRequired[list[EncodedImage]]
    reference_date: NotRequired[str]


def resolve_credentials(account_id: str | None, api_token: str | None) -> tuple[str, str]:
    """Return the account id and API token, falling back to the environment variables.

    Args:
        account_id: str | None
            Cloudflare account id given to the client, or `None` to read `CLOUDFLARE_ACCOUNT_ID`.
        api_token: str | None
            Cloudflare API token given to the client, or `None` to read `CLOUDFLARE_API_TOKEN`.
    """

    account_id = account_id or os.environ.get(ACCOUNT_ID_VARIABLE)
    api_token = api_token or os.environ.get(API_TOKEN_VARIABLE)
    if not account_id:
        raise ClairicConfigurationError(
            f"Pass account_id or set the {ACCOUNT_ID_VARIABLE} environment variable"
        )
    if not api_token:
        raise ClairicConfigurationError(
            f"Pass api_token or set the {API_TOKEN_VARIABLE} environment variable"
        )
    return account_id, api_token


def build_endpoint(base_url: str, account_id: str) -> str:
    """Return the URL of the Clairic model for an account.

    Args:
        base_url: str
            Cloudflare API root, such as `https://api.cloudflare.com/client/v4`.
        account_id: str
            Cloudflare account id.

    Usage:
    >>> build_endpoint("https://api.cloudflare.com/client/v4/", "abc123")
    'https://api.cloudflare.com/client/v4/accounts/abc123/ai/run/@cf/cloudflare/clairic'
    """

    api_root = base_url.rstrip("/")
    endpoint = f"{api_root}/accounts/{account_id}/ai/run/@cf/cloudflare/clairic"
    return endpoint


def build_headers(api_token: str) -> dict[str, str]:
    """Return the headers of a Clairic request: the bearer token and the SDK's user agent.

    Args:
        api_token: str
            Cloudflare API token, sent as a bearer token.

    Usage:
    >>> build_headers("my-token")
    {'Authorization': 'Bearer my-token', 'User-Agent': 'clairic-python/...'}
    """

    return {
        "Authorization": f"Bearer {api_token}",
        "User-Agent": f"clairic-python/{__version__}",
    }


def build_body(
    state: str,
    model: ExtractionModelType,
    reference_date: dt.date | None,
    images: Sequence[ImageInput] | None = None,
) -> ClairicRequest:
    """Return the body of a Clairic request; `model` is compiled first, so its errors come first.

    Args:
        state: str
            Text to extract from.
        model: ExtractionModelType
            Extraction model, compiled into the `fields` of the request.
        reference_date: dt.date | None
            Date that relative dates are resolved against, or `None` for Clairic's default.
        images: Sequence[ImageInput] | None
            PNG, JPEG or WebP images, in reading order.

    Usage:
    >>> from pydantic import create_model
    >>> from clairic.answers import NumberAnswer
    >>> Invoice = create_model("Invoice", total=NumberAnswer[float])
    >>> body = build_body("Total due: $120.", Invoice, dt.date(2026, 12, 1))
    >>> body["fields"]
    {'total': {'type': 'number'}}
    >>> body["reference_date"]
    '2026-12-01'
    """

    fields = compile_fields(model)
    if not state and not images:
        raise ValueError("state must be non-empty unless images are provided")
    body: ClairicRequest = {"model": "clairic", "state": state, "fields": fields}
    if images:
        body["images"] = _encode_images(images)
    if reference_date is not None:
        if isinstance(reference_date, dt.datetime):
            reference_date = reference_date.date()
        body["reference_date"] = reference_date.isoformat()
    return body


def _encode_images(images: Sequence[ImageInput]) -> list[EncodedImage]:
    """Bound the batch before reading files and while accumulating base64 data."""

    if isinstance(images, (str, bytes)):
        raise ValueError("Pass images as a sequence of bytes, Path objects or data URLs")
    if len(images) > 32:
        raise ValueError("A request accepts at most 32 images")

    encoded: list[EncodedImage] = []
    size = 0
    for image in images:
        item = encode_image(image)
        size += len(item["base64"])
        _check_body_size(size)
        encoded.append(item)
    return encoded


def build_request(
    client: httpx2.Client | httpx2.AsyncClient,
    url: str,
    headers: dict[str, str],
    body: ClairicRequest,
) -> httpx2.Request:
    """Check the exact JSON bytes the client will send, including text and field definitions."""

    request = client.build_request("POST", url, headers=headers, json=body)
    _check_body_size(len(request.content))
    return request


def _check_body_size(size: int) -> None:
    """Reject a request exceeding Clairic's limit on encoded bytes."""

    if size > 16 * 1024 * 1024:
        raise ValueError("The request body must be at most 16 MiB")
