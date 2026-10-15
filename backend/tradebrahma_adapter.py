from __future__ import annotations

"""Small, read-only adapter for TradeBrahma's public HTTP data.

This module deliberately exposes only the three public resources used by the
clone routes.  It does not accept a URL or headers from a request, does not
follow redirects, and never sends authorization or cookie headers upstream.
"""

import os
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx


DEFAULT_UPSTREAM_BASE = "https://tradebrahma.in"
UPSTREAM_BASE_ENV = "TRADEBRAHMA_UPSTREAM_BASE"

# Keep the timeout finite for every phase of a request.  The values are long
# enough for the public JSON endpoints but short enough not to tie up a local
# worker when the upstream is unavailable.
UPSTREAM_TIMEOUT = httpx.Timeout(connect=3.0, read=8.0, write=3.0, pool=3.0)

MAX_BASE_URL_LENGTH = 256
MAX_QUERY_LENGTH = 64
MAX_SEARCH_LIMIT = 50
DEFAULT_SEARCH_LIMIT = 25
MAX_MESSAGES_LIMIT = 100
DEFAULT_MESSAGES_LIMIT = 50
MAX_MESSAGES_OFFSET = 10_000

MAX_OPTIONS_RESPONSE_BYTES = 512 * 1024
MAX_SEARCH_RESPONSE_BYTES = 512 * 1024
MAX_MESSAGES_RESPONSE_BYTES = 2 * 1024 * 1024


class TradeBrahmaConfigurationError(ValueError):
    """The configured upstream base is not a safe HTTP(S) origin."""


class TradeBrahmaUpstreamError(RuntimeError):
    """A bounded, user-safe description of an upstream failure."""

    def __init__(self, detail: str, *, status_code: int = 502, code: str = "upstream_error") -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code
        self.code = code


def normalize_upstream_base(value: str | None = None) -> str:
    """Return a normalized HTTP(S) origin from configuration.

    The value is configuration-only, never a request parameter.  Restricting
    it to an origin (rather than allowing an arbitrary path) means every
    adapter request below is made to one of the fixed public paths.  This also
    rejects credentials, query strings, fragments, unsupported schemes, and
    malformed ports before httpx sees the value.
    """

    raw = os.getenv(UPSTREAM_BASE_ENV, DEFAULT_UPSTREAM_BASE) if value is None else value
    if not isinstance(raw, str):
        raise TradeBrahmaConfigurationError("TradeBrahma upstream base must be an HTTP(S) origin.")
    raw = raw.strip()
    if not raw or len(raw) > MAX_BASE_URL_LENGTH or any(character.isspace() for character in raw):
        raise TradeBrahmaConfigurationError("TradeBrahma upstream base must be a valid HTTP(S) origin.")

    try:
        parsed = urlsplit(raw)
        scheme = parsed.scheme.lower()
        hostname = parsed.hostname
        port = parsed.port  # Accessing .port validates malformed/out-of-range ports.
    except ValueError as exc:
        raise TradeBrahmaConfigurationError("TradeBrahma upstream base must be a valid HTTP(S) origin.") from exc

    if scheme not in {"http", "https"} or not hostname:
        raise TradeBrahmaConfigurationError("TradeBrahma upstream base must use http:// or https://.")
    if parsed.username is not None or parsed.password is not None:
        raise TradeBrahmaConfigurationError("TradeBrahma upstream base must not contain credentials.")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise TradeBrahmaConfigurationError("TradeBrahma upstream base must contain only an HTTP(S) origin.")

    hostname = hostname.rstrip(".").lower()
    if not hostname:
        raise TradeBrahmaConfigurationError("TradeBrahma upstream base must include a host.")
    host = f"[{hostname}]" if ":" in hostname and not hostname.startswith("[") else hostname
    netloc = host if port is None else f"{host}:{port}"
    return urlunsplit((scheme, netloc, "", "", ""))


def _bounded_text(value: str, *, name: str, max_length: int = MAX_QUERY_LENGTH) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be text.")
    value = value.strip()
    if not value or len(value) > max_length or any(ord(character) < 32 for character in value):
        raise ValueError(f"{name} must be 1–{max_length} characters.")
    return value


def _bounded_integer(value: int, *, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}.")
    return value


class TradeBrahmaAdapter:
    """Read-only client for fixed, publicly accessible TradeBrahma paths."""

    def __init__(
        self,
        upstream_base: str | None = None,
        *,
        timeout: httpx.Timeout | None = None,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        # Validate an explicitly supplied base immediately.  The environment
        # is resolved lazily so a bad deployment setting becomes a clear API
        # configuration response rather than preventing the local app from
        # starting or serving its other routes.
        if upstream_base is not None:
            normalize_upstream_base(upstream_base)
        self._upstream_base = upstream_base
        self.timeout = timeout or UPSTREAM_TIMEOUT
        self._client_factory = client_factory

    @property
    def upstream_base(self) -> str:
        return normalize_upstream_base(self._upstream_base)

    async def _get_json(
        self,
        path: str,
        *,
        params: dict[str, int | str] | None = None,
        max_response_bytes: int,
        resource_name: str,
    ) -> dict[str, Any] | list[Any]:
        # Paths are constants in this module.  Keeping this check local makes
        # future additions fail closed instead of turning this into an open
        # proxy.
        if not path.startswith("/") or "?" in path or "#" in path or ".." in path:
            raise TradeBrahmaConfigurationError("Invalid fixed TradeBrahma resource path.")

        url = f"{self.upstream_base}{path}"
        request_headers = {"Accept": "application/json"}
        try:
            client_factory = self._client_factory or httpx.AsyncClient
            async with client_factory(timeout=self.timeout, follow_redirects=False) as client:
                response = await client.get(url, params=params, headers=request_headers)
        except httpx.TimeoutException as exc:
            raise TradeBrahmaUpstreamError(
                f"TradeBrahma {resource_name} request timed out.",
                status_code=504,
                code="upstream_timeout",
            ) from exc
        except httpx.RequestError as exc:
            raise TradeBrahmaUpstreamError(
                f"TradeBrahma {resource_name} request failed.",
                status_code=502,
                code="upstream_unavailable",
            ) from exc

        if response.status_code < 200 or response.status_code >= 300:
            if response.status_code == 429:
                detail = f"TradeBrahma rate-limited the {resource_name} request; retry later."
                code = "upstream_rate_limited"
            else:
                detail = f"TradeBrahma rejected the {resource_name} request (HTTP {response.status_code})."
                code = "upstream_http_error"
            raise TradeBrahmaUpstreamError(detail, status_code=502, code=code)

        content_length = response.headers.get("content-length")
        try:
            if content_length is not None and int(content_length) > max_response_bytes:
                raise TradeBrahmaUpstreamError(
                    f"TradeBrahma returned an oversized {resource_name} response.",
                    status_code=502,
                    code="upstream_payload_too_large",
                )
        except ValueError:
            # An invalid Content-Length is not trusted; the actual body size
            # check below still bounds the response we accept.
            pass

        content = response.content
        if len(content) > max_response_bytes:
            raise TradeBrahmaUpstreamError(
                f"TradeBrahma returned an oversized {resource_name} response.",
                status_code=502,
                code="upstream_payload_too_large",
            )
        try:
            payload = response.json()
        except (ValueError, TypeError) as exc:
            raise TradeBrahmaUpstreamError(
                f"TradeBrahma returned invalid JSON for {resource_name}.",
                status_code=502,
                code="upstream_invalid_json",
            ) from exc
        if not isinstance(payload, (dict, list)):
            raise TradeBrahmaUpstreamError(
                f"TradeBrahma returned an invalid {resource_name} payload.",
                status_code=502,
                code="upstream_invalid_payload",
            )
        return payload

    async def ema_scanner_options(self) -> dict[str, Any] | list[Any]:
        return await self._get_json(
            "/api/ema-scanner-1210/options",
            max_response_bytes=MAX_OPTIONS_RESPONSE_BYTES,
            resource_name="EMA scanner options",
        )

    async def search_ema_instruments(self, query: str, limit: int = DEFAULT_SEARCH_LIMIT) -> dict[str, Any] | list[Any]:
        query = _bounded_text(query, name="q")
        limit = _bounded_integer(limit, name="limit", minimum=1, maximum=MAX_SEARCH_LIMIT)
        return await self._get_json(
            "/api/ema-scanner-1210/search",
            params={"q": query, "limit": limit},
            max_response_bytes=MAX_SEARCH_RESPONSE_BYTES,
            resource_name="EMA instrument search",
        )

    async def public_messages(
        self,
        limit: int = DEFAULT_MESSAGES_LIMIT,
        offset: int = 0,
    ) -> dict[str, Any] | list[Any]:
        limit = _bounded_integer(limit, name="limit", minimum=1, maximum=MAX_MESSAGES_LIMIT)
        offset = _bounded_integer(offset, name="offset", minimum=0, maximum=MAX_MESSAGES_OFFSET)
        return await self._get_json(
            "/api/messages",
            params={"limit": limit, "offset": offset},
            max_response_bytes=MAX_MESSAGES_RESPONSE_BYTES,
            resource_name="public messages",
        )
