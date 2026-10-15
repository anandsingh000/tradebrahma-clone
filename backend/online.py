from __future__ import annotations

"""Session-only online market-data adapters.

The adapters intentionally support read-only quote retrieval. Credentials stay
in process memory, never in SQLite, logs, API responses, or browser storage.
Paper execution consumes the returned quote but never calls a broker order API.
"""

import asyncio
import json
import math
import re
import secrets
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen


MAX_SECRET = 8192
UPSTOX_QUOTE_URL = "https://api.upstox.com/v2/market-quote/ltp"
UPSTOX_TOKEN_URL = "https://api.upstox.com/v2/login/authorization/token"
UPSTOX_DIALOG_URL = "https://api.upstox.com/v2/login/authorization/dialog"
ANGEL_QUOTE_URL = "https://apiconnect.angelone.in/rest/secure/angelbroking/market/v1/quote/"
DHAN_QUOTE_URL = "https://api.dhan.co/v2/marketfeed/ltp"
ANGEL_MASTER_URL = "https://margincalculator.angelone.in/OpenAPI_File/files/OpenAPIScripMaster.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _secret(value: object, name: str, required: bool = True) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str) or len(value) > MAX_SECRET or any(ord(char) < 32 for char in value):
        raise ValueError(f"{name} is invalid.")
    value = value.strip()
    if required and not value:
        raise ValueError(f"{name} is required.")
    return value


def _json_request(url: str, *, headers: dict[str, str], data: bytes | None = None, method: str = "GET") -> dict:
    request = Request(url, data=data, method=method, headers=headers)
    try:
        with urlopen(request, timeout=12) as response:
            payload = json.loads(response.read(1_000_000))
    except HTTPError as exc:
        raise ValueError(f"Online provider rejected the request (HTTP {exc.code}). Check token and instrument.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise ValueError("Online provider request failed or timed out. Check internet access and credentials.") from exc
    if not isinstance(payload, dict):
        raise ValueError("Online provider returned an invalid response.")
    return payload


def _instrument_master() -> list[dict]:
    request = Request(ANGEL_MASTER_URL, headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.loads(response.read(80_000_000))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
        raise ValueError("Official Angel instrument master is unavailable; retry later.") from exc
    if not isinstance(payload, list) or len(payload) > 400_000:
        raise ValueError("Official instrument master returned an invalid payload.")
    return payload


async def search_instruments(query: str, exchange: str = "NSE") -> list[dict]:
    query = query.strip().upper()
    exchange = exchange.strip().upper()
    if exchange not in {"NSE", "NFO", "BSE", "BFO", "MCX"} or not 2 <= len(query) <= 64 or any(ord(char) < 32 for char in query):
        raise ValueError("Use a supported exchange and a search of 2–64 characters.")
    raw = await asyncio.to_thread(_instrument_master)
    results: list[dict] = []
    for item in raw:
        if not isinstance(item, dict) or item.get("exch_seg") != exchange:
            continue
        symbol = str(item.get("symbol", ""))
        name = str(item.get("name", ""))
        token = str(item.get("token", ""))
        if not re.fullmatch(r"[0-9]{1,25}", token) or not symbol or not (query in symbol.upper() or query in name.upper() or query == token):
            continue
        results.append({"symbol": symbol, "name": name, "exchange": exchange, "token": token, "expiry": item.get("expiry"), "strike": item.get("strike")})
        if len(results) >= 50:
            break
    return results


def _finite(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _upstox_quote(credentials: dict[str, str]) -> dict:
    instrument_key = quote(credentials["instrument_key"], safe="")
    payload = _json_request(
        f"{UPSTOX_QUOTE_URL}?instrument_key={instrument_key}",
        headers={"Authorization": f"Bearer {credentials['access_token']}", "Accept": "application/json"},
    )
    data = payload.get("data")
    if not isinstance(data, dict) or not data:
        raise ValueError("Upstox returned no quote for this instrument key.")
    item = next(iter(data.values()))
    if not isinstance(item, dict):
        raise ValueError("Upstox returned an invalid quote payload.")
    ltp = _finite(item.get("last_price", item.get("ltp")))
    if ltp is None or ltp < 0:
        raise ValueError("Upstox quote did not contain a valid last price.")
    return {"provider": "UPSTOX", "symbol": credentials["instrument_key"], "instrumentKey": credentials["instrument_key"], "exchange": credentials["instrument_key"].split("|", 1)[0], "ltp": ltp, "change": _finite(item.get("change")), "changePercent": _finite(item.get("change_percent", item.get("percent_change"))), "sourceAsOf": None}


def _angel_quote(credentials: dict[str, str]) -> dict:
    payload = _json_request(
        ANGEL_QUOTE_URL,
        method="POST",
        data=json.dumps({"mode": "LTP", "exchangeTokens": {credentials["exchange"]: [credentials["symbol_token"]]}}).encode(),
        headers={"Authorization": f"Bearer {credentials['token'].removeprefix('Bearer ').strip()}", "Content-Type": "application/json", "Accept": "application/json", "X-PrivateKey": credentials["api_key"], "X-UserType": "USER", "X-SourceID": "WEB", "X-ClientLocalIP": "127.0.0.1", "X-ClientPublicIP": "127.0.0.1", "X-MACAddress": "00:00:00:00:00:00", "X-ClientCode": credentials["client_id"]},
    )
    fetched = payload.get("data", {}).get("fetched") if isinstance(payload.get("data"), dict) else None
    item = fetched[0] if isinstance(fetched, list) and fetched and isinstance(fetched[0], dict) else None
    if item is None:
        raise ValueError("Angel One returned no quote for this exchange/token.")
    ltp = _finite(item.get("ltp"))
    if ltp is None or ltp < 0:
        raise ValueError("Angel One quote did not contain a valid last price.")
    return {"provider": "ANGEL_ONE", "symbol": item.get("tradingSymbol") or credentials["symbol_token"], "instrumentKey": credentials["symbol_token"], "exchange": credentials["exchange"], "ltp": ltp, "change": _finite(item.get("netChange")), "changePercent": None, "sourceAsOf": None}


def _dhan_quote(credentials: dict[str, str]) -> dict:
    security_id = credentials["security_id"]
    payload = _json_request(
        DHAN_QUOTE_URL,
        method="POST",
        data=json.dumps({credentials["exchange_segment"]: [int(security_id)]}).encode(),
        headers={"access-token": credentials["access_token"], "client-id": credentials["client_id"], "Content-Type": "application/json", "Accept": "application/json"},
    )
    data = payload.get("data", {})
    item = data.get(credentials["exchange_segment"]) if isinstance(data, dict) else None
    if isinstance(item, list):
        item = item[0] if item else None
    if not isinstance(item, dict):
        raise ValueError("DhanHQ returned no quote for this segment/security ID.")
    ltp = _finite(item.get("last_price", item.get("ltp")))
    if ltp is None or ltp < 0:
        raise ValueError("DhanHQ quote did not contain a valid last price.")
    return {"provider": "DHANHQ", "symbol": security_id, "instrumentKey": security_id, "exchange": credentials["exchange_segment"], "ltp": ltp, "change": _finite(item.get("net_change")), "changePercent": _finite(item.get("percent_change")), "sourceAsOf": None}


class OnlineData:
    def __init__(self):
        self._credentials: dict[str, str] = {}
        self._oauth: dict[str, str] = {}
        self._quote: dict | None = None
        self._status = "NOT_CONNECTED"
        self._message = "No online data provider configured."
        self._lock = asyncio.Lock()

    @property
    def quote(self) -> dict | None:
        return dict(self._quote) if self._quote else None

    def public_state(self) -> dict:
        return {"provider": self._credentials.get("provider"), "status": self._status, "message": self._message, "instrument": self._quote.get("instrumentKey") if self._quote else None, "lastUpdate": self._quote.get("receivedAt") if self._quote else None, "quote": self.quote}

    def disconnect(self) -> None:
        self._credentials.clear()
        self._oauth.clear()
        self._quote = None
        self._status = "NOT_CONNECTED"
        self._message = "Online data session cleared."

    def configure(self, payload: dict) -> dict:
        provider = _secret(payload.get("provider"), "provider").upper()
        if provider not in {"UPSTOX", "ANGEL_ONE", "DHANHQ"}:
            raise ValueError("Choose Upstox, Angel One SmartAPI, or DhanHQ.")
        credentials = {"provider": provider}
        if provider == "UPSTOX":
            credentials.update({"access_token": _secret(payload.get("access_token"), "Upstox access token"), "instrument_key": _secret(payload.get("instrument_key"), "Upstox instrument key")})
        elif provider == "ANGEL_ONE":
            exchange = _secret(payload.get("exchange"), "Angel exchange").upper()
            token = _secret(payload.get("symbol_token"), "Angel symbol token")
            if exchange not in {"NSE", "NFO", "BSE", "BFO", "MCX"} or not token.isascii() or not token.isdigit() or len(token) > 25:
                raise ValueError("Angel exchange or symbol token is invalid.")
            credentials.update({"token": _secret(payload.get("token"), "Angel JWT"), "api_key": _secret(payload.get("api_key"), "Angel API key"), "client_id": _secret(payload.get("client_id"), "Angel client code"), "exchange": exchange, "symbol_token": token})
        else:
            credentials.update({"access_token": _secret(payload.get("access_token"), "DhanHQ access token"), "client_id": _secret(payload.get("client_id"), "DhanHQ client ID"), "exchange_segment": _secret(payload.get("exchange_segment"), "DhanHQ exchange segment").upper(), "security_id": _secret(payload.get("security_id"), "DhanHQ security ID")})
            if not credentials["security_id"].isdigit():
                raise ValueError("DhanHQ security ID must be numeric.")
        self._credentials = credentials
        self._status = "CONNECTING"
        self._message = "Credentials accepted in memory; requesting an online quote."
        return self.public_state()

    def _fetch(self) -> dict:
        provider = self._credentials.get("provider")
        if provider == "UPSTOX":
            result = _upstox_quote(self._credentials)
        elif provider == "ANGEL_ONE":
            result = _angel_quote(self._credentials)
        elif provider == "DHANHQ":
            result = _dhan_quote(self._credentials)
        else:
            raise ValueError("No online provider configured.")
        result["receivedAt"] = _now()
        result["staleAfterSeconds"] = 20
        return result

    async def refresh(self) -> dict:
        async with self._lock:
            try:
                self._quote = await asyncio.to_thread(self._fetch)
                self._status = "CONNECTED"
                self._message = "Online quote received. Paper orders use this observed price only."
            except ValueError as exc:
                self._status = "ERROR"
                self._message = str(exc)
                raise
            return self.public_state()

    def start_oauth(self, client_id: str, client_secret: str, redirect_uri: str, instrument_key: str = "") -> str:
        client_id = _secret(client_id, "Upstox client ID")
        client_secret = _secret(client_secret, "Upstox client secret")
        redirect_uri = _secret(redirect_uri, "Upstox redirect URI")
        if not redirect_uri.startswith("http://127.0.0.1:") and not redirect_uri.startswith("http://localhost:"):
            raise ValueError("For local use, Upstox redirect URI must point to localhost.")
        state = secrets.token_urlsafe(24)
        self._oauth = {"state": state, "client_id": client_id, "client_secret": client_secret, "redirect_uri": redirect_uri, "instrument_key": _secret(instrument_key, "Upstox instrument key", required=False)}
        return f"{UPSTOX_DIALOG_URL}?{urlencode({'client_id': client_id, 'redirect_uri': redirect_uri, 'response_type': 'code', 'state': state})}"

    async def finish_oauth(self, code: str, state: str) -> None:
        if not self._oauth or not secrets.compare_digest(state, self._oauth.get("state", "")):
            raise ValueError("Upstox OAuth state is invalid or expired.")
        form = urlencode({"code": _secret(code, "OAuth code"), "client_id": self._oauth["client_id"], "client_secret": _secret(self._oauth.get("client_secret", ""), "Upstox client secret"), "redirect_uri": self._oauth["redirect_uri"], "grant_type": "authorization_code"}).encode()
        payload = await asyncio.to_thread(lambda: _json_request(UPSTOX_TOKEN_URL, method="POST", data=form, headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}))
        token = payload.get("access_token")
        if not isinstance(token, str) or not token:
            raise ValueError("Upstox did not return an access token.")
        instrument_key = self._oauth.get("instrument_key", "")
        self._credentials = {"provider": "UPSTOX", "access_token": token, "instrument_key": instrument_key}
        self._oauth.clear()
