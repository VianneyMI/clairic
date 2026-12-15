"""Sync and async Clairic clients over the Workers AI REST API."""

from __future__ import annotations

import contextlib
import datetime as dt
from collections.abc import Generator, Sequence
from types import TracebackType
from typing import Self, TypeVar

import httpx2
from anyio import to_thread
from pydantic import BaseModel

from clairic._client.images import ImageInput
from clairic._client.request import (
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    build_body,
    build_endpoint,
    build_headers,
    build_request,
    resolve_credentials,
)
from clairic._client.response import parse_response
from clairic.errors import APIConnectionError, APITimeoutError
from clairic.result import Result

M = TypeVar("M", bound=BaseModel)


class _ClientBase:
    """Credentials and endpoint shared by the sync and async clients."""

    def __init__(self, *, account_id: str | None, api_token: str | None, base_url: str) -> None:
        self.account_id, api_token = resolve_credentials(account_id, api_token)
        self._headers = build_headers(api_token)
        self._url = build_endpoint(base_url, self.account_id)

    def __repr__(self) -> str:
        return f"{type(self).__name__}(account_id={self.account_id!r})"


@contextlib.contextmanager
def _transport_errors() -> Generator[None]:
    """Turn httpx2 transport failures into clairic's connection errors."""

    try:
        yield
    except httpx2.TimeoutException as error:
        raise APITimeoutError(f"Clairic did not answer in time: {error}") from error
    except httpx2.TransportError as error:
        raise APIConnectionError(f"Could not reach Cloudflare: {error}") from error


class Clairic(_ClientBase):
    """Client for Cloudflare Clairic.

    Credentials default to the `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` environment
    variables. Close the client, or use it as a context manager, to release its connections.

    ```python
    with Clairic() as clairic:
        res = clairic.extract(text, InvoiceExtraction)
    ```

    Args:
        account_id: str | None
            Cloudflare account id.
        api_token: str | None
            Cloudflare API token.
        base_url: str
            Cloudflare API root, to route requests through a proxy.
        timeout: float | httpx2.Timeout
            Seconds to wait for a response. Ignored when `http_client` is given.
        http_client: httpx2.Client | None
            HTTP client to send requests with, for custom transports or proxies. The client does not
            close it.

    Raises:
        ClairicConfigurationError:
            When the account id or the token is neither passed nor set in the environment.
    """

    def __init__(
        self,
        *,
        account_id: str | None = None,
        api_token: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float | httpx2.Timeout = DEFAULT_TIMEOUT,
        http_client: httpx2.Client | None = None,
    ) -> None:
        super().__init__(account_id=account_id, api_token=api_token, base_url=base_url)
        self._owns_http_client = http_client is None
        self._http_client = http_client or httpx2.Client(timeout=timeout)

    def extract(
        self,
        state: str,
        model: type[M],
        *,
        images: Sequence[ImageInput] | None = None,
        reference_date: dt.date | None = None,
    ) -> Result[M]:
        """Extract the fields of `model` from text, images or both.

        Each field of `model` declares its Clairic type through its answer type, its
        settings through the answer's last type argument, and its instructions through
        `Field(description=...)`.

        Args:
            state: str
                Text to read. Pass `""` for images alone. The text, images and field definitions
                must fit in 65,273 tokens per prompt.
            model: type[M]
                Extraction model whose fields are answer types.
            images: Sequence[bytes | Path | str] | None
                Up to 32 PNG, JPEG or WebP images, read in order before the text. Pass each as
                bytes, a `pathlib.Path` or a base64 data URL. Remote URLs are not accepted.
                Each image may be up to 4 MiB before encoding. The whole JSON request must
                fit in 16 MiB. Image tokens count toward billed input.
            reference_date: date | None
                Date that anchors dates written without a year and relative computations, such
                as "net 30". Set it whenever a field depends on today's date.

        Returns:
            Answers in an instance of `model`, with the token usage and the Workers AI request id.

        Raises:
            ModelDefinitionError:
                When `model` cannot be sent to Clairic, before any request.
            ValueError:
                When both inputs are empty, an image is unsupported or a size limit is exceeded.
            OSError:
                When an image file cannot be read.
            AuthenticationError:
                When Cloudflare rejects the credentials.
            InvalidRequestError:
                When Cloudflare rejects the content of the request `extract` sends.
            ContextWindowExceededError:
                When the input and field definitions exceed the context window.
            APIError:
                For any other error response, or answers that do not fit `model`.
            APIConnectionError:
                When Cloudflare cannot be reached; `APITimeoutError` on timeout.
        """

        payload = build_body(state, model, reference_date, images)
        request = build_request(self._http_client, self._url, self._headers, payload)
        with _transport_errors():
            response = self._http_client.send(request)
        result = parse_response(response, model)
        return result

    def close(self) -> None:
        """Close the HTTP connections, unless the HTTP client was passed in."""

        if self._owns_http_client:
            self._http_client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


class AsyncClairic(_ClientBase):
    """Async client for Cloudflare Clairic.

    Same options and behavior as `Clairic`, with `extract` as a coroutine.

    ```python
    async with AsyncClairic() as clairic:
        res = await clairic.extract(text, InvoiceExtraction)
    ```

    Args:
        account_id: str | None
            Cloudflare account id.
        api_token: str | None
            Cloudflare API token.
        base_url: str
            Cloudflare API root, to route requests through a proxy.
        timeout: float | httpx2.Timeout
            Seconds to wait for a response. Ignored when `http_client` is given.
        http_client: httpx2.AsyncClient | None
            HTTP client to send requests with. The client does not close it.

    Raises:
        ClairicConfigurationError:
            When the account id or the token is neither passed nor set in the environment.
    """

    def __init__(
        self,
        *,
        account_id: str | None = None,
        api_token: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float | httpx2.Timeout = DEFAULT_TIMEOUT,
        http_client: httpx2.AsyncClient | None = None,
    ) -> None:
        super().__init__(account_id=account_id, api_token=api_token, base_url=base_url)
        self._owns_http_client = http_client is None
        self._http_client = http_client or httpx2.AsyncClient(timeout=timeout)

    async def extract(
        self,
        state: str,
        model: type[M],
        *,
        images: Sequence[ImageInput] | None = None,
        reference_date: dt.date | None = None,
    ) -> Result[M]:
        """Extract the fields of `model` from text, images or both. See `Clairic.extract`."""

        if images:
            payload = await to_thread.run_sync(build_body, state, model, reference_date, images)
        else:
            payload = build_body(state, model, reference_date)
        request = build_request(self._http_client, self._url, self._headers, payload)
        with _transport_errors():
            response = await self._http_client.send(request)
        result = parse_response(response, model)
        return result

    async def aclose(self) -> None:
        """Close the HTTP connections, unless the HTTP client was passed in."""

        if self._owns_http_client:
            await self._http_client.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.aclose()
