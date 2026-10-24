from __future__ import annotations

"""Public NSE/BSE equity-universe loader.

Upstox publishes exchange instrument masters as gzip-compressed JSON files.  We
use those files only for public instrument identity and exchange membership;
prices and research metrics still come from the configured read-only quote
path.  The loader keeps a short in-process cache so a dashboard refresh does
not redownload several megabytes of instrument metadata.
"""

import asyncio
import gzip
import json
import time
from collections.abc import Iterable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


NSE_INSTRUMENTS_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"
BSE_INSTRUMENTS_URL = "https://assets.upstox.com/market-quote/instruments/exchange/BSE.json.gz"
INSTRUMENT_USER_AGENT = "tradebrahma-clone/1.0"
UNIVERSE_TTL_SECONDS = 6 * 60 * 60
MAX_INSTRUMENT_BYTES = 100 * 1024 * 1024

# The exchange masters also contain bonds, government securities, ETFs and
# derivatives.  These are the ordinary equity/security groups used for the
# stock universe.  The exact count changes as exchanges list or retire issues.
NSE_EQUITY_TYPES = frozenset({"EQ", "BE", "SM", "ST"})
BSE_EQUITY_TYPES = frozenset({"A", "B", "E", "X", "XT"})
NON_STOCK_NAME_MARKERS = (
    "MUTUAL FUND",
    "EXCHANGE TRADED FUND",
    " ETF",
    "BOND",
    "DEBENTURE",
    "NCD",
    "GILT",
    "TREASURY",
    "SOVEREIGN",
    "G-SEC",
    "G SEC",
    "STRIP",
)

_universe: list[dict] | None = None
_loaded_at = 0.0
_lock = asyncio.Lock()


def _download_json_gz(url: str) -> list[dict]:
    request = Request(
        url,
        method="GET",
        headers={
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
            "User-Agent": INSTRUMENT_USER_AGENT,
        },
    )
    try:
        with urlopen(request, timeout=45) as response:
            raw = response.read(MAX_INSTRUMENT_BYTES)
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise ValueError("Upstox exchange instrument master is unavailable; retry later.") from exc
    try:
        payload = json.loads(gzip.decompress(raw))
    except (OSError, EOFError, gzip.BadGzipFile, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Upstox exchange instrument master returned invalid JSON.") from exc
    if not isinstance(payload, list) or len(payload) > 200_000:
        raise ValueError("Upstox exchange instrument master returned an invalid payload.")
    return [item for item in payload if isinstance(item, dict)]


def _is_equity(item: dict, exchange: str) -> bool:
    if item.get("segment") != f"{exchange}_EQ":
        return False
    instrument_type = str(item.get("instrument_type") or "").upper()
    allowed = NSE_EQUITY_TYPES if exchange == "NSE" else BSE_EQUITY_TYPES
    if instrument_type not in allowed:
        return False
    # Indian mutual-fund ISINs use the INF prefix; they are not company
    # equity listings even when the exchange master places them in BSE_EQ.
    isin = str(item.get("isin") or "").upper()
    if isin.startswith("INF"):
        return False
    name = str(item.get("name") or "").upper()
    return not any(marker in name for marker in NON_STOCK_NAME_MARKERS)


def _record(item: dict, exchange: str) -> dict | None:
    symbol = str(item.get("trading_symbol") or "").strip().upper()
    instrument_key = str(item.get("instrument_key") or "").strip()
    if not symbol or not instrument_key:
        return None
    return {
        "symbol": symbol,
        "name": str(item.get("name") or symbol).strip(),
        "exchange": exchange,
        "exchanges": [exchange],
        "isin": str(item.get("isin") or "").strip() or None,
        "instrumentKey": instrument_key,
        "instrumentType": str(item.get("instrument_type") or "").strip() or None,
    }


def build_universe(nse_items: Iterable[dict], bse_items: Iterable[dict]) -> list[dict]:
    """Normalise the two exchange masters and merge duplicate ISINs.

    NSE is preferred when a company is listed on both exchanges because the
    existing MoneyMind quote path already uses NSE symbols.  BSE-only issues
    remain available, and their exchange membership is retained in the row.
    """

    merged: dict[str, dict] = {}
    fallback_keys: set[str] = set()
    for exchange, items in (("NSE", nse_items), ("BSE", bse_items)):
        for item in items:
            if not isinstance(item, dict) or not _is_equity(item, exchange):
                continue
            record = _record(item, exchange)
            if record is None:
                continue
            isin = record["isin"]
            key = f"ISIN:{isin}" if isin else f"LISTING:{exchange}:{record['symbol']}"
            if key.startswith("LISTING:") and key in fallback_keys:
                continue
            if key.startswith("LISTING:"):
                fallback_keys.add(key)
            current = merged.get(key)
            if current is None:
                merged[key] = record
                continue
            if exchange not in current["exchanges"]:
                current["exchanges"].append(exchange)
            # Prefer the NSE quote identity when both listings share an ISIN.
            if current["exchange"] != "NSE" and exchange == "NSE":
                current.update(
                    {
                        "symbol": record["symbol"],
                        "name": record["name"],
                        "exchange": record["exchange"],
                        "instrumentKey": record["instrumentKey"],
                        "instrumentType": record["instrumentType"],
                    }
                )
    result = list(merged.values())
    for item in result:
        item["exchanges"] = sorted(set(item["exchanges"]))
    result.sort(key=lambda item: (item["symbol"], item["exchange"], item["isin"] or ""))
    return result


async def load_universe(*, force: bool = False) -> list[dict]:
    global _universe, _loaded_at
    now = time.monotonic()
    if _universe is not None and not force and now - _loaded_at < UNIVERSE_TTL_SECONDS:
        return _universe
    async with _lock:
        now = time.monotonic()
        if _universe is not None and not force and now - _loaded_at < UNIVERSE_TTL_SECONDS:
            return _universe
        nse_items, bse_items = await asyncio.gather(
            asyncio.to_thread(_download_json_gz, NSE_INSTRUMENTS_URL),
            asyncio.to_thread(_download_json_gz, BSE_INSTRUMENTS_URL),
        )
        built = build_universe(nse_items, bse_items)
        if not built:
            raise ValueError("No NSE/BSE equity instruments were found.")
        _universe = built
        _loaded_at = time.monotonic()
        return _universe


def filter_universe(rows: Iterable[dict], query: str = "", exchange: str = "all") -> list[dict]:
    needle = query.strip().upper()
    exchange_filter = exchange.strip().upper()
    result = []
    for row in rows:
        exchanges = {str(item).upper() for item in row.get("exchanges", [])}
        if exchange_filter not in {"", "ALL"} and exchange_filter not in exchanges:
            continue
        if needle and needle not in f"{row.get('symbol', '')} {row.get('name', '')} {row.get('isin', '')}".upper():
            continue
        result.append(dict(row))
    return result


async def search_universe(query: str, limit: int = 25) -> list[dict]:
    if len(query.strip()) < 2:
        return []
    rows = filter_universe(await load_universe(), query)
    rows.sort(key=lambda row: (not row["symbol"].startswith(query.strip().upper()), row["symbol"]))
    return rows[: max(1, min(limit, 100))]


def clear_cache() -> None:
    global _universe, _loaded_at
    _universe = None
    _loaded_at = 0.0
