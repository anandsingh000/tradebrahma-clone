from __future__ import annotations

"""Session-only Upstox Analytics Token market-data client.

The Analytics Token is read-only and is kept only in process memory.  This
client resolves the small clean-room universe through Upstox's instrument
search endpoint, then requests live quotes in one Full Market Quotes V3 call.
It deliberately does not expose or persist the token and never calls an order
endpoint.
"""

import asyncio
import json
import math
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


UPSTOX_INSTRUMENT_SEARCH_URL = "https://api.upstox.com/v2/instruments/search"
UPSTOX_FULL_QUOTES_URL = "https://api.upstox.com/v3/market-quote/quotes"
MAX_TOKEN_LENGTH = 8192
QUOTE_CACHE_SECONDS = 15.0
QUOTE_BATCH_SIZE = 500
UPSTOX_USER_AGENT = "tradebrahma-clone/1.0"

INDEX_KEYS = {
    "NIFTY 50": "NSE_INDEX|Nifty 50",
    "NIFTY BANK": "NSE_INDEX|Nifty Bank",
    "SENSEX": "BSE_INDEX|SENSEX",
}
INDEX_SEARCH = {
    "NIFTY 50": ("Nifty 50", "NSE"),
    "NIFTY BANK": ("Nifty Bank", "NSE"),
    "SENSEX": ("Sensex", "BSE"),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _finite(value: object) -> float | None:
    try:
        number = float(str(value))
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _token(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TOKEN_LENGTH or any(ord(char) < 32 for char in value):
        raise ValueError("Upstox Analytics Token is invalid or missing.")
    return value.strip()


def _get_json(url: str, token: str) -> dict:
    request = Request(
        url,
        method="GET",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            # Upstox is protected by a CDN that blocks urllib's default
            # Python-urllib user agent before it reaches token validation.
            "User-Agent": UPSTOX_USER_AGENT,
        },
    )
    try:
        with urlopen(request, timeout=15) as response:
            payload = json.loads(response.read(20_000_000))
    except HTTPError as exc:
        detail = ""
        decoded: dict = {}
        try:
            raw_error = exc.read(100_000)
            parsed_error = json.loads(raw_error.decode("utf-8", "replace"))
            if isinstance(parsed_error, dict):
                decoded = parsed_error
                errors = decoded.get("errors")
                first_error = errors[0] if isinstance(errors, list) and errors else None
                if isinstance(first_error, dict):
                    detail = str(first_error.get("message") or first_error.get("errorCode") or "").strip()
                detail = detail or str(decoded.get("detail") or decoded.get("message") or "").strip()
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            pass
        error_name = str(decoded.get("error_name") or "")
        error_code = str(decoded.get("error_code") or "")
        if "browser_signature_banned" in f"{detail} {error_name}".lower() or error_code == "1010":
            raise ValueError("Upstox blocked the request before token validation. Retry the connection.") from exc
        if exc.code in {401, 403}:
            suffix = f" ({detail})" if detail else ""
            raise ValueError(f"Upstox rejected the Analytics Token{suffix}. The token was not changed by this app.") from exc
        raise ValueError(f"Upstox market-data request failed (HTTP {exc.code}).") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise ValueError("Upstox market-data request failed or timed out. Check internet access.") from exc
    if not isinstance(payload, dict):
        raise ValueError("Upstox returned an invalid market-data response.")
    return payload


def _search_instrument(token: str, query: str, exchange: str, segment: str) -> dict | None:
    params = urlencode({"query": query, "exchanges": exchange, "segments": segment, "page_number": 1, "records": 30})
    payload = _get_json(f"{UPSTOX_INSTRUMENT_SEARCH_URL}?{params}", token)
    data = payload.get("data")
    if not isinstance(data, list):
        return None
    candidates = [item for item in data if isinstance(item, dict) and item.get("instrument_key")]
    if not candidates:
        return None
    query_upper = query.strip().upper()
    exact = next(
        (
            item
            for item in candidates
            if str(item.get("trading_symbol", "")).upper() == query_upper
            or str(item.get("short_name", "")).upper() == query_upper
            or str(item.get("name", "")).upper() == query_upper
        ),
        None,
    )
    return exact or candidates[0]


def _full_quotes(token: str, instrument_keys: list[str]) -> dict:
    if not instrument_keys:
        return {}
    params = urlencode({"instrument_key": ",".join(instrument_keys)})
    payload = _get_json(f"{UPSTOX_FULL_QUOTES_URL}?{params}", token)
    data = payload.get("data")
    if not isinstance(data, dict):
        raise ValueError("Upstox returned no full market quotes for the requested instruments.")
    return data


def _full_quotes_batched(token: str, instrument_keys: list[str]) -> dict:
    """Fetch a large instrument set without exceeding one request's URL size."""

    result: dict = {}
    for start in range(0, len(instrument_keys), QUOTE_BATCH_SIZE):
        result.update(_full_quotes(token, instrument_keys[start : start + QUOTE_BATCH_SIZE]))
    return result


def _normalise_instrument_key(value: object) -> str:
    raw = str(value or "")
    return raw.replace(":", "|", 1) if ":" in raw and "|" not in raw else raw


def _quote_from_item(item: dict, instrument_key: str) -> dict | None:
    ltp = _finite(item.get("last_price"))
    if ltp is None or ltp < 0:
        return None
    net_change = _finite(item.get("net_change"))
    previous_close = _finite(item.get("prev_close_price"))
    if previous_close is None and net_change is not None:
        previous_close = ltp - net_change
    change_percent = _finite(item.get("change_percent"))
    if change_percent is None and net_change is not None and previous_close is not None and previous_close != 0:
        change_percent = (net_change / previous_close) * 100
    ohlc: dict = {}
    raw_ohlc = item.get("ohlc")
    if isinstance(raw_ohlc, dict):
        ohlc = raw_ohlc
    return {
        "provider": "UPSTOX",
        "symbol": str(item.get("symbol") or instrument_key),
        "instrumentKey": instrument_key,
        "exchange": instrument_key.split("|", 1)[0],
        "ltp": ltp,
        "change": net_change,
        "changePercent": change_percent,
        "previousClose": previous_close,
        "volume": _finite(item.get("volume", ohlc.get("volume"))),
        "yearHigh": _finite(item.get("year_high")),
        "yearLow": _finite(item.get("year_low")),
        "sourceAsOf": item.get("timestamp") if isinstance(item.get("timestamp"), str) else ohlc.get("ts"),
        "receivedAt": _now(),
    }


class UpstoxAnalyticsData:
    """Read-only Upstox market-data state for the MoneyMind dashboard."""

    def __init__(self) -> None:
        self._access_token = ""
        self._status = "NOT_CONNECTED"
        self._message = "No Upstox Analytics Token configured."
        self._quotes: dict[str, dict] = {}
        self._instrument_keys: dict[str, str] = {}
        self._last_refresh_monotonic = 0.0
        self._last_update: str | None = None
        self._lock = asyncio.Lock()

    def public_state(self) -> dict:
        return {
            "provider": "UPSTOX" if self._access_token else None,
            "mode": "ANALYTICS_TOKEN_READ_ONLY" if self._access_token else None,
            "status": self._status,
            "message": self._message,
            "instrument": None,
            "lastUpdate": self._last_update,
            "quote": None,
            "quoteCount": len(self._quotes),
        }

    def configure(self, access_token: object) -> dict:
        self._access_token = _token(access_token)
        self._status = "CONNECTING"
        self._message = "Analytics Token accepted in memory; testing Upstox market data."
        self._quotes.clear()
        self._instrument_keys.clear()
        self._last_refresh_monotonic = 0.0
        self._last_update = None
        return self.public_state()

    def disconnect(self) -> dict:
        self._access_token = ""
        self._status = "NOT_CONNECTED"
        self._message = "Upstox Analytics Token cleared from server memory."
        self._quotes.clear()
        self._instrument_keys.clear()
        self._last_refresh_monotonic = 0.0
        self._last_update = None
        return self.public_state()

    async def refresh(
        self,
        stock_symbols: list[str],
        index_symbols: list[str],
        instrument_keys: dict[str, str] | None = None,
    ) -> dict:
        if not self._access_token:
            return {"stocks": {}, "tickers": {}, "lastUpdated": None, "missing": []}
        requested_stocks = list(dict.fromkeys(symbol.strip().upper() for symbol in stock_symbols if symbol.strip()))
        requested_indexes = [label for label in dict.fromkeys(index_symbols) if label in INDEX_KEYS]
        requested_local_keys = requested_stocks + requested_indexes
        if requested_local_keys and self._last_refresh_monotonic and time.monotonic() - self._last_refresh_monotonic < QUOTE_CACHE_SECONDS:
            if all(key in self._quotes for key in requested_local_keys):
                return self._result(requested_stocks, requested_indexes, [])

        async with self._lock:
            if requested_local_keys and self._last_refresh_monotonic and time.monotonic() - self._last_refresh_monotonic < QUOTE_CACHE_SECONDS:
                if all(key in self._quotes for key in requested_local_keys):
                    return self._result(requested_stocks, requested_indexes, [])
            try:
                known_instruments = {
                    str(symbol).strip().upper(): str(instrument_key).strip()
                    for symbol, instrument_key in (instrument_keys or {}).items()
                    if str(symbol).strip() and str(instrument_key).strip()
                }
                self._instrument_keys.update(known_instruments)
                stock_searches = await asyncio.gather(
                    *(
                        asyncio.to_thread(_search_instrument, self._access_token, symbol, "NSE", "EQ")
                        for symbol in requested_stocks
                        if symbol not in self._instrument_keys
                    ),
                    return_exceptions=True,
                )
                search_index = 0
                missing: list[str] = []
                for symbol in requested_stocks:
                    if symbol in self._instrument_keys:
                        continue
                    result = stock_searches[search_index]
                    search_index += 1
                    if isinstance(result, Exception) or not isinstance(result, dict):
                        missing.append(symbol)
                        continue
                    instrument_key = str(result.get("instrument_key", ""))
                    if instrument_key:
                        self._instrument_keys[symbol] = instrument_key
                    else:
                        missing.append(symbol)

                for label in requested_indexes:
                    if label in self._instrument_keys:
                        continue
                    fixed_key = INDEX_KEYS[label]
                    self._instrument_keys[label] = fixed_key

                requested_map = {
                    local_key: self._instrument_keys[local_key]
                    for local_key in requested_local_keys
                    if local_key in self._instrument_keys and local_key not in self._quotes
                }
                if requested_map:
                    raw_quotes = await asyncio.to_thread(_full_quotes_batched, self._access_token, list(requested_map.values()))
                    quote_by_instrument: dict[str, dict] = {}
                    for response_key, item in raw_quotes.items():
                        if not isinstance(item, dict):
                            continue
                        instrument_key = _normalise_instrument_key(item.get("instrument_token") or response_key)
                        quote = _quote_from_item(item, instrument_key)
                        if quote:
                            quote_by_instrument[instrument_key] = quote
                    for local_key, instrument_key in requested_map.items():
                        quote = quote_by_instrument.get(instrument_key)
                        if quote:
                            self._quotes[local_key] = quote
                        elif local_key not in missing:
                            missing.append(local_key)

                missing_indexes = [label for label in requested_indexes if label not in self._quotes]
                if missing_indexes:
                    index_searches = await asyncio.gather(
                        *(
                            asyncio.to_thread(_search_instrument, self._access_token, INDEX_SEARCH[label][0], INDEX_SEARCH[label][1], "INDEX")
                            for label in missing_indexes
                        ),
                        return_exceptions=True,
                    )
                    retry_map: dict[str, str] = {}
                    for label, result in zip(missing_indexes, index_searches):
                        if isinstance(result, dict) and result.get("instrument_key"):
                            self._instrument_keys[label] = str(result["instrument_key"])
                            retry_map[label] = self._instrument_keys[label]
                    if retry_map:
                        raw_retry = await asyncio.to_thread(_full_quotes_batched, self._access_token, list(retry_map.values()))
                        for response_key, item in raw_retry.items():
                            if not isinstance(item, dict):
                                continue
                            instrument_key = _normalise_instrument_key(item.get("instrument_token") or response_key)
                            quote = _quote_from_item(item, instrument_key)
                            if quote:
                                for label, expected_key in retry_map.items():
                                    if expected_key == instrument_key:
                                        self._quotes[label] = quote
                                        break
                    missing = [item for item in missing if item not in self._quotes]
                self._last_refresh_monotonic = time.monotonic()
                self._last_update = _now() if self._quotes else None
                if not self._quotes:
                    raise ValueError("Upstox returned no live quotes. Check the Analytics Token and market-data access.")
                self._status = "CONNECTED"
                self._message = "Upstox Analytics Token connected. Live prices and changes are enabled; research metrics remain local until a fundamentals feed is connected."
                return self._result(requested_stocks, requested_indexes, missing)
            except ValueError as exc:
                self._status = "ERROR"
                self._message = str(exc)
                raise

    def _result(self, stocks: list[str], indexes: list[str], missing: list[str]) -> dict:
        return {
            "stocks": {symbol: self._quotes[symbol] for symbol in stocks if symbol in self._quotes},
            "tickers": {label: self._quotes[label] for label in indexes if label in self._quotes},
            "lastUpdated": self._last_update,
            "missing": sorted(set(missing)),
        }
