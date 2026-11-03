from __future__ import annotations

"""Broad Indian-market technical and fundamental research feed.

TradingView's public scanner supplies a broad NSE universe in one request.  It
is used here as a read-only research source; the existing Upstox integration
continues to own live quote authentication.  The feed is deliberately
best-effort and cached so a provider outage never turns into fabricated data.
"""

import asyncio
import json
import logging
import math
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from tradingview_screener.column import Column
    from tradingview_screener.query import Query

    AVAILABLE = True
except Exception:  # pragma: no cover - optional dependency in minimal installs
    Column = None  # type: ignore[assignment]
    Query = None  # type: ignore[assignment]
    AVAILABLE = False


UNIVERSE_TTL_SECONDS = 10 * 60
MAX_UNIVERSE_ROWS = 8_000


def _positive_int_env(name: str, default: int, minimum: int = 1) -> int:
    try:
        return max(minimum, int(os.getenv(name, str(default))))
    except ValueError:
        return default


PROVIDER_ATTEMPTS = _positive_int_env("RESEARCH_PROVIDER_ATTEMPTS", 2)
PROVIDER_TIMEOUT_SECONDS = _positive_int_env("RESEARCH_PROVIDER_TIMEOUT_SECONDS", 20, minimum=5)
PROVIDER_FAILURE_COOLDOWN_SECONDS = _positive_int_env("RESEARCH_PROVIDER_FAILURE_COOLDOWN_SECONDS", 300)
RESEARCH_CACHE_PATH = Path(
    os.getenv(
        "RESEARCH_CACHE_PATH",
        str(Path(tempfile.gettempdir()) / "indian_market_terminal_research.json"),
    )
)
logger = logging.getLogger("indian_market_terminal.research")

SCANNER_COLUMNS = [
    "name",
    "description",
    "close",
    "change",
    "volume",
    "relative_volume_10d_calc",
    "Recommend.All",
    "Recommend.MA",
    "Recommend.Other",
    "RSI",
    "MACD.macd",
    "MACD.signal",
    "ADX",
    "SMA20",
    "SMA50",
    "SMA200",
    "EMA20",
    "price_52_week_high",
    "price_52_week_low",
    "all_time_high",
    "all_time_low",
    "market_cap_basic",
    "sector",
    "industry",
    "price_earnings_ttm",
    "price_book_fq",
    "price_sales_ratio",
    "return_on_equity",
    "return_on_assets",
    "earnings_per_share_basic_ttm",
    "total_revenue",
    "net_income",
    "gross_margin",
    "operating_margin",
    "net_margin",
    "debt_to_equity",
    "current_ratio",
    "free_cash_flow",
    "total_revenue_yoy_growth_fq",
    "total_revenue_yoy_growth_ttm",
    "net_income_yoy_growth_fq",
    "net_income_yoy_growth_ttm",
]

_cache: tuple[float, list[dict[str, Any]]] | None = None
_lock = asyncio.Lock()
_feed_state: dict[str, Any] = {
    "status": "UNAVAILABLE",
    "source": "TRADINGVIEW_PUBLIC_SCANNER",
    "lastUpdated": None,
    "lastError": None,
    "message": "Research provider has not returned a verified snapshot yet.",
}
_provider_retry_after = 0.0


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _set_feed_state(**values: Any) -> None:
    _feed_state.update(values)


def research_feed_state() -> dict[str, Any]:
    """Return a public, non-secret health summary for the research feed."""

    return dict(_feed_state)


def _read_disk_cache() -> tuple[list[dict[str, Any]], str | None]:
    try:
        payload = json.loads(RESEARCH_CACHE_PATH.read_text(encoding="utf-8"))
        rows = payload.get("rows") if isinstance(payload, dict) else None
        saved_at = payload.get("savedAt") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or not rows:
            return [], None
        valid_rows = [row for row in rows[:MAX_UNIVERSE_ROWS] if isinstance(row, dict)]
        return valid_rows, saved_at if isinstance(saved_at, str) else None
    except (OSError, ValueError, TypeError):
        return [], None


def _write_disk_cache(rows: list[dict[str, Any]]) -> str | None:
    saved_at = _utc_timestamp()
    temporary = RESEARCH_CACHE_PATH.with_suffix(f"{RESEARCH_CACHE_PATH.suffix}.tmp")
    try:
        RESEARCH_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(
            json.dumps({"savedAt": saved_at, "rows": rows}, separators=(",", ":")),
            encoding="utf-8",
        )
        temporary.replace(RESEARCH_CACHE_PATH)
        return saved_at
    except (OSError, TypeError, ValueError) as exc:
        logger.warning("Could not persist research cache at %s: %s", RESEARCH_CACHE_PATH, exc)
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        return None


def _clean(value: object) -> object:
    if value is None:
        return None
    try:
        if hasattr(value, "item"):
            value = getattr(value, "item")()
        if isinstance(value, float) and (not math.isfinite(value)):
            return None
        return value
    except Exception:
        return None


def _number(value: object, digits: int = 2) -> float | None:
    clean = _clean(value)
    try:
        number = float(str(clean))
    except (TypeError, ValueError):
        return None
    return round(number, digits) if math.isfinite(number) else None


def _rating_label(value: float | None) -> str:
    if value is None:
        return "Unavailable"
    if value >= 0.5:
        return "Strong Buy"
    if value >= 0.1:
        return "Buy"
    if value > -0.1:
        return "Neutral"
    if value > -0.5:
        return "Sell"
    return "Strong Sell"


def _market_cap_tier(market_cap_cr: float | None) -> str:
    if market_cap_cr is None:
        return "Unknown"
    if market_cap_cr >= 100_000:
        return "Large"
    if market_cap_cr >= 20_000:
        return "Mid"
    if market_cap_cr >= 5_000:
        return "Small"
    return "Micro"


def _percent_below_high(price: float | None, high: float | None) -> float | None:
    if price is None or high is None or high <= 0:
        return None
    return round((high - price) / high * 100, 1)


def _percent_above_low(price: float | None, low: float | None) -> float | None:
    if price is None or low is None or low <= 0:
        return None
    return round((price - low) / low * 100, 1)


def _valuation_status(pe: float | None, pb: float | None) -> str:
    """Classify valuation from transparent public valuation multiples."""

    multiple = pe if pe is not None and pe > 0 else pb if pb is not None and pb > 0 else None
    if multiple is None:
        return "UNAVAILABLE"
    if pe is not None and pe > 0:
        return "UNDERVALUED" if multiple <= 15 else "NEUTRAL" if multiple <= 30 else "OVERVALUED"
    return "UNDERVALUED" if multiple <= 1.5 else "NEUTRAL" if multiple <= 3 else "OVERVALUED"


def _row(raw: dict) -> dict[str, Any]:
    values = {key: _clean(value) for key, value in raw.items()}
    ticker = str(values.get("ticker") or "")
    symbol = ticker.split(":", 1)[1] if ":" in ticker else ticker
    listing_exchange = ticker.split(":", 1)[0] if ":" in ticker else "NSE"
    market_cap_cr = _number(values.get("market_cap_basic"), 0)
    if market_cap_cr is not None:
        market_cap_cr = round(market_cap_cr / 10_000_000, 0)
    rating = _number(values.get("Recommend.All"), 3)
    price = _number(values.get("close"))
    high_52w = _number(values.get("price_52_week_high"))
    low_52w = _number(values.get("price_52_week_low"))
    all_time_high = _number(values.get("all_time_high"))
    all_time_low = _number(values.get("all_time_low"))
    pe = _number(values.get("price_earnings_ttm"))
    pb = _number(values.get("price_book_fq"))
    revenue = _number(values.get("total_revenue"), 0)
    net_income = _number(values.get("net_income"), 0)

    if price is not None and high_52w and low_52w and high_52w != low_52w:
        position_52w = round((price - low_52w) / (high_52w - low_52w) * 100, 1)
    else:
        position_52w = None

    sma50 = _number(values.get("SMA50"))
    sma200 = _number(values.get("SMA200"))
    above_sma50 = price is not None and sma50 is not None and price > sma50
    above_sma200 = price is not None and sma200 is not None and price > sma200
    sma50_above_200 = sma50 is not None and sma200 is not None and sma50 > sma200
    trend = "Uptrend" if above_sma50 and above_sma200 and sma50_above_200 else "Downtrend" if price is not None and sma200 is not None and price < sma200 else "Sideways"
    technical_score = None if rating is None else max(0, min(100, round(50 + rating * 50)))
    fundamental_score = _fundamental_score(values)
    combined_score = _combined_score(technical_score, fundamental_score)

    return {
        "symbol": symbol,
        "listingExchange": listing_exchange,
        "name": str(values.get("description") or values.get("name") or symbol),
        "sector": values.get("sector") or "Unknown",
        "industry": values.get("industry") or "Unknown",
        "marketCap": _market_cap_tier(market_cap_cr),
        "marketCapCr": market_cap_cr,
        "price": price,
        "change": _number(values.get("change")),
        "volume": _number(values.get("volume"), 0),
        "relativeVolume": _number(values.get("relative_volume_10d_calc")),
        "technicalScore": technical_score,
        "fundamentalScore": fundamental_score,
        "score": combined_score,
        "signal": _signal(combined_score),
        "technicalRating": rating,
        "technicalRatingLabel": _rating_label(rating),
        "rsi": _number(values.get("RSI"), 1),
        "adx": _number(values.get("ADX"), 1),
        "macd": _number(values.get("MACD.macd")),
        "macdSignal": _number(values.get("MACD.signal")),
        "sma20": _number(values.get("SMA20")),
        "sma50": _number(values.get("SMA50")),
        "sma200": _number(values.get("SMA200")),
        "ema20": _number(values.get("EMA20")),
        "high52": high_52w,
        "low52": low_52w,
        "position52w": position_52w,
        "allTimeHigh": all_time_high,
        "allTimeLow": all_time_low,
        "percentBelowAllTimeHigh": _percent_below_high(price, all_time_high),
        "percentAboveAllTimeLow": _percent_above_low(price, all_time_low),
        "pe": pe,
        "pb": pb,
        "valuationStatus": _valuation_status(pe, pb),
        "ps": _number(values.get("price_sales_ratio")),
        "eps": _number(values.get("earnings_per_share_basic_ttm")),
        "roe": _number(values.get("return_on_equity")),
        "roa": _number(values.get("return_on_assets")),
        "grossMargin": _number(values.get("gross_margin")),
        "operatingMargin": _number(values.get("operating_margin")),
        "netMargin": _number(values.get("net_margin")),
        "debtToEquity": _number(values.get("debt_to_equity")),
        "currentRatio": _number(values.get("current_ratio")),
        "revenueGrowth": _number(values.get("total_revenue_yoy_growth_ttm")),
        "quarterRevenueGrowth": _number(values.get("total_revenue_yoy_growth_fq")),
        "earningsGrowth": _number(values.get("net_income_yoy_growth_ttm")),
        "quarterEarningsGrowth": _number(values.get("net_income_yoy_growth_fq")),
        "revenueCr": _rupees_to_crore(revenue),
        "netIncomeCr": _rupees_to_crore(net_income),
        "freeCashFlowCr": _rupees_to_crore(_number(values.get("free_cash_flow"), 0)),
        "trend": trend,
        "strategies": _strategies(values, trend, rating),
        "dataSource": "TRADINGVIEW_PUBLIC_SCANNER",
        "researchStatus": "VERIFIED_PUBLIC_SCANNER_FIELDS",
    }


def to_moneymind_stock(row: dict[str, Any]) -> dict[str, Any]:
    """Adapt a public research row to the existing MoneyMind stock contract."""

    fundamentals_metrics = {
        key: value
        for key, value in {
            "revenue": row.get("revenueCr"),
            "net_income": row.get("netIncomeCr"),
            "free_cash_flow": row.get("freeCashFlowCr"),
        }.items()
        if value is not None
    }
    fundamentals = {
        "status": "VERIFIED" if fundamentals_metrics else "PARTIAL",
        "source": "TradingView public scanner",
        "unit": "INR crore",
        "metrics": fundamentals_metrics,
        "rejected": [],
        "message": "Revenue, net income and cash-flow fields are public scanner values normalized to INR crore." if fundamentals_metrics else "No statement value was published for this symbol in the public scanner.",
    }
    return {
        "symbol": row["symbol"],
        "name": row["name"],
        "sector": row["sector"],
        "industry": row["industry"],
        "marketCap": row["marketCap"],
        "marketCapCr": row.get("marketCapCr"),
        "score": row.get("score") or 0,
        "signal": row.get("signal") or "UNAVAILABLE",
        "price": row.get("price"),
        "change": row.get("change"),
        "pe": row.get("pe"),
        "forwardPe": None,
        "eps": row.get("eps"),
        "roe": row.get("roe"),
        "revenueGrowth": row.get("revenueGrowth"),
        "earningsGrowth": row.get("earningsGrowth"),
        "rsi": row.get("rsi") or 0,
        "adx": row.get("adx") or 0,
        "volume": row.get("relativeVolume") or 0,
        "actualVolume": row.get("volume"),
        "trend": row.get("trend") or "Unavailable",
        "strategies": row.get("strategies", []),
        "stopLoss": None,
        "target": None,
        "high52": row.get("high52"),
        "low52": row.get("low52"),
        "allTimeHigh": row.get("allTimeHigh"),
        "allTimeLow": row.get("allTimeLow"),
        "percentBelowAllTimeHigh": row.get("percentBelowAllTimeHigh"),
        "percentAboveAllTimeLow": row.get("percentAboveAllTimeLow"),
        "valuationStatus": row.get("valuationStatus") or _valuation_status(row.get("pe"), row.get("pb")),
        "isLive": False,
        "technicalScore": row.get("technicalScore"),
        "fundamentalScore": row.get("fundamentalScore"),
        "technicalRating": row.get("technicalRating"),
        "technicalRatingLabel": row.get("technicalRatingLabel"),
        "macd": row.get("macd"),
        "macdSignal": row.get("macdSignal"),
        "sma20": row.get("sma20"),
        "sma50": row.get("sma50"),
        "sma200": row.get("sma200"),
        "ema20": row.get("ema20"),
        "position52w": row.get("position52w"),
        "pb": row.get("pb"),
        "ps": row.get("ps"),
        "roa": row.get("roa"),
        "grossMargin": row.get("grossMargin"),
        "operatingMargin": row.get("operatingMargin"),
        "netMargin": row.get("netMargin"),
        "debtToEquity": row.get("debtToEquity"),
        "currentRatio": row.get("currentRatio"),
        "quarterRevenueGrowth": row.get("quarterRevenueGrowth"),
        "quarterEarningsGrowth": row.get("quarterEarningsGrowth"),
        "revenueCr": row.get("revenueCr"),
        "netIncomeCr": row.get("netIncomeCr"),
        "freeCashFlowCr": row.get("freeCashFlowCr"),
        "dataSource": row.get("dataSource"),
        "researchStatus": row.get("researchStatus"),
        "fundamentals": fundamentals,
    }


def _rupees_to_crore(value: float | None) -> float | None:
    return round(value / 10_000_000, 2) if value is not None else None


def _fundamental_score(values: dict[str, Any]) -> int | None:
    components: list[float] = []
    pe = _number(values.get("price_earnings_ttm"))
    roe = _number(values.get("return_on_equity"))
    revenue_growth = _number(values.get("total_revenue_yoy_growth_ttm"))
    earnings_growth = _number(values.get("net_income_yoy_growth_ttm"))
    debt = _number(values.get("debt_to_equity"))
    margin = _number(values.get("net_margin"))
    if pe is not None:
        components.append(80 if 0 < pe <= 15 else 65 if pe <= 25 else 45 if pe <= 40 else 25)
    if roe is not None:
        components.append(max(0, min(100, 50 + roe * 2)))
    if revenue_growth is not None:
        components.append(max(0, min(100, 50 + revenue_growth)))
    if earnings_growth is not None:
        components.append(max(0, min(100, 50 + earnings_growth)))
    if debt is not None:
        components.append(80 if debt < 0.5 else 65 if debt < 1 else 45 if debt < 2 else 25)
    if margin is not None:
        components.append(max(0, min(100, 50 + margin * 2)))
    return round(sum(components) / len(components)) if components else None


def _combined_score(technical: int | None, fundamental: int | None) -> int | None:
    if technical is None and fundamental is None:
        return None
    if technical is None:
        return fundamental
    if fundamental is None:
        return technical
    return round(technical * 0.6 + fundamental * 0.4)


def _signal(score: int | None) -> str:
    if score is None:
        return "UNAVAILABLE"
    if score >= 75:
        return "STRONG BUY"
    if score >= 62:
        return "BUY"
    if score >= 45:
        return "NEUTRAL"
    if score >= 30:
        return "SELL"
    return "STRONG SELL"


def _strategies(values: dict[str, Any], trend: str, rating: float | None) -> list[str]:
    strategies: list[str] = []
    if trend == "Uptrend":
        strategies.append("long_term")
    if rating is not None and rating >= 0.5:
        strategies.append("technical_buy")
    if _number(values.get("relative_volume_10d_calc"), 2) is not None and float(values["relative_volume_10d_calc"]) >= 2:
        strategies.append("volume_surge")
    if _number(values.get("return_on_equity")) is not None and float(values["return_on_equity"]) >= 15:
        strategies.append("quality")
    if _number(values.get("total_revenue_yoy_growth_ttm")) is not None and float(values["total_revenue_yoy_growth_ttm"]) >= 10:
        strategies.append("growth")
    if _number(values.get("price_earnings_ttm")) is not None and 0 < float(values["price_earnings_ttm"]) <= 25:
        strategies.append("value")
    return list(dict.fromkeys(strategies))


def _fetch_exchange(exchange: str) -> list[dict[str, Any]]:
    if Query is None or Column is None:
        return []
    last_error: Exception | None = None
    for attempt in range(1, PROVIDER_ATTEMPTS + 1):
        try:
            query = Query().set_markets("india").select(*SCANNER_COLUMNS).where(
                Column("exchange") == exchange,
            ).order_by("market_cap_basic", ascending=False).limit(MAX_UNIVERSE_ROWS)
            _, frame = query.get_scanner_data(timeout=PROVIDER_TIMEOUT_SECONDS)
            return [_row(item) for item in frame.to_dict("records")]
        except Exception as exc:  # provider/network errors must not abort the other exchange
            last_error = exc
            if attempt < PROVIDER_ATTEMPTS:
                time.sleep(0.5 * attempt)
    assert last_error is not None
    raise last_error


def _fetch_combined() -> list[dict[str, Any]]:
    """Fetch NSE and BSE in one scanner request.

    The public scanner rate-limits cloud IPs aggressively. A single bounded
    request avoids the two-request burst that caused the deployed service to
    receive HTTP 429 responses while preserving both exchanges.
    """

    if Query is None or Column is None:
        return []
    last_error: Exception | None = None
    for attempt in range(1, PROVIDER_ATTEMPTS + 1):
        try:
            query = Query().set_markets("india").select(*SCANNER_COLUMNS).where(
                Column("exchange").isin(("NSE", "BSE")),
            ).order_by("market_cap_basic", ascending=False).limit(MAX_UNIVERSE_ROWS)
            _, frame = query.get_scanner_data(timeout=PROVIDER_TIMEOUT_SECONDS)
            return [_row(item) for item in frame.to_dict("records")]
        except Exception as exc:
            last_error = exc
            if attempt < PROVIDER_ATTEMPTS:
                time.sleep(0.5 * attempt)
    assert last_error is not None
    raise last_error


def _fetch_sync() -> list[dict[str, Any]]:
    if not AVAILABLE or Query is None or Column is None:
        raise RuntimeError("tradingview-screener is not installed or could not be imported")
    try:
        rows = _fetch_combined()
        errors: list[str] = []
    except Exception as combined_exc:
        detail = f"combined: {type(combined_exc).__name__}: {str(combined_exc)[:200]}"
        errors = [detail]
        logger.warning("TradingView combined research request failed: %s", detail)
        rows = []
        for exchange in ("NSE", "BSE"):
            try:
                rows.extend(_fetch_exchange(exchange))
            except Exception as exc:
                detail = f"{exchange}: {type(exc).__name__}: {str(exc)[:200]}"
                errors.append(detail)
                logger.warning("TradingView %s research request failed: %s", exchange, detail)

    if not rows:
        raise RuntimeError("; ".join(errors) if errors else "TradingView returned no rows")

    # Keep one research row per symbol where the public scanner exposes the
    # same company on both exchanges; prefer the NSE listing for quote/search
    # compatibility, while retaining the listing exchange in the row.
    merged: dict[str, dict[str, Any]] = {}
    for row in rows:
        symbol = str(row.get("symbol") or "").upper()
        if not symbol or "." in symbol:
            continue
        current = merged.get(symbol)
        if current is None or (current.get("listingExchange") != "NSE" and row.get("listingExchange") == "NSE"):
            merged[symbol] = row
    result = sorted(merged.values(), key=lambda row: (-(row.get("marketCapCr") or 0), row["symbol"]))
    if errors:
        logger.warning("Research feed is partial; successful rows=%s, failures=%s", len(result), "; ".join(errors))
    return result


async def load_research_universe(*, force: bool = False) -> list[dict[str, Any]]:
    global _cache, _provider_retry_after
    now = time.monotonic()
    if _cache is not None and not force and _cache[0] > now:
        return _cache[1]
    if not force and _provider_retry_after > now:
        disk_rows, saved_at = _read_disk_cache()
        if _cache is not None:
            disk_rows = _cache[1]
            saved_at = _feed_state.get("lastUpdated")
        if disk_rows:
            _cache = (time.monotonic() + UNIVERSE_TTL_SECONDS, disk_rows)
            _set_feed_state(
                status="STALE_CACHE",
                source="TRADINGVIEW_PUBLIC_SCANNER_CACHE",
                lastUpdated=saved_at,
                lastError=_feed_state.get("lastError"),
                message="The public research provider is temporarily unavailable; showing the last verified snapshot.",
            )
            return disk_rows
        return []
    async with _lock:
        now = time.monotonic()
        if _cache is not None and not force and _cache[0] > now:
            return _cache[1]
        if not force and _provider_retry_after > now:
            return []
        try:
            rows = await asyncio.to_thread(_fetch_sync)
        except Exception as exc:
            rows = []
            error = f"{type(exc).__name__}: {str(exc)[:240]}"
            _provider_retry_after = time.monotonic() + PROVIDER_FAILURE_COOLDOWN_SECONDS
            logger.warning("Research provider unavailable: %s", error)
        else:
            error = None
        if rows:
            _provider_retry_after = 0.0
            _cache = (time.monotonic() + UNIVERSE_TTL_SECONDS, rows)
            saved_at = _write_disk_cache(rows) or _utc_timestamp()
            _set_feed_state(
                status="LIVE",
                source="TRADINGVIEW_PUBLIC_SCANNER",
                lastUpdated=saved_at,
                lastError=None,
                message="Technical and fundamental fields are loaded from the public TradingView scanner.",
            )
            return rows

        disk_rows, saved_at = _read_disk_cache()
        if _cache is not None:
            disk_rows = _cache[1]
            saved_at = _feed_state.get("lastUpdated")
        if disk_rows:
            _cache = (time.monotonic() + UNIVERSE_TTL_SECONDS, disk_rows)
            _set_feed_state(
                status="STALE_CACHE",
                source="TRADINGVIEW_PUBLIC_SCANNER_CACHE",
                lastUpdated=saved_at,
                lastError=error,
                message="The public research provider is temporarily unavailable; showing the last verified snapshot.",
            )
            return disk_rows

        _set_feed_state(
            status="UNAVAILABLE",
            source="TRADINGVIEW_PUBLIC_SCANNER",
            lastUpdated=None,
            lastError=error,
            message="The public research provider is temporarily unavailable; showing the local clean-room snapshot.",
        )
        return rows


def filter_research_rows(
    rows: list[dict[str, Any]],
    *,
    query: str = "",
    cap: str = "all",
    sector: str = "all",
    strategy: str = "all",
    min_score: int | None = None,
) -> list[dict[str, Any]]:
    needle = query.strip().upper()
    result: list[dict[str, Any]] = []
    for row in rows:
        if cap != "all" and str(row.get("marketCap") or "").lower() != cap.lower():
            continue
        if sector not in {"", "all"} and not _sector_matches(row, sector):
            continue
        if strategy != "all" and strategy not in row.get("strategies", []):
            continue
        if min_score is not None and (row.get("score") is None or row["score"] < min_score):
            continue
        if needle and needle not in f"{row.get('symbol', '')} {row.get('name', '')} {row.get('industry', '')}".upper():
            continue
        result.append(dict(row))
    return result


def _view_matches(row: dict[str, Any], view: str) -> bool:
    score = row.get("score") or 0
    rating = row.get("technicalRating")
    roe = row.get("roe") or 0
    revenue_growth = row.get("revenueGrowth") or 0
    earnings_growth = row.get("earningsGrowth") or 0
    pe = row.get("pe")
    trend = row.get("trend")
    strategies = set(row.get("strategies", []))
    if view in {"sector_screener", "strategy", "universe", "analyzer", "portfolio", "my_watchlist"}:
        return True
    technical_ready = row.get("technicalScore") is not None
    fundamental_ready = row.get("fundamentalScore") is not None
    rsi = row.get("rsi")
    sma20 = row.get("sma20")
    sma50 = row.get("sma50")
    sma200 = row.get("sma200")
    if view in {"swing", "short_term_trading"}:
        return technical_ready and bool((rating is not None and rating >= 0.1) or (row.get("relativeVolume") or 0) >= 1.5)
    if view == "period_10":
        # Short horizon: fresh momentum with usable daily indicators, avoiding
        # rows that only have fundamental cards or extreme exhaustion readings.
        return (
            technical_ready
            and rating is not None
            and rating >= 0.2
            and rsi is not None
            and 45 <= rsi <= 75
            and sma20 is not None
        )
    if view == "period_20":
        # Swing horizon: price structure must be aligned across the 20/50/200
        # averages; this is intentionally narrower than a short-term signal.
        return (
            technical_ready
            and rating is not None
            and rating >= 0.1
            and sma50 is not None
            and sma200 is not None
            and row.get("price") is not None
            and row["price"] > sma50 > sma200
        )
    if view == "period_30":
        # Position horizon: combine a usable technical row with evidence of
        # business quality/growth, without requiring the 20-day trigger.
        return (
            technical_ready
            and fundamental_ready
            and (
                roe >= 15
                or (revenue_growth >= 10 and earnings_growth >= 10)
            )
        )
    if view in {"long_term", "lt_1y", "lt_3y", "lt_5y"}:
        return trend == "Uptrend" or "long_term" in strategies or roe >= 10
    if view == "period_20":
        return score >= 70 and trend == "Uptrend"
    if view == "bullish_trend":
        return trend == "Uptrend"
    if view == "growth_factor":
        return "growth" in strategies or revenue_growth >= 10 or earnings_growth >= 10
    if view == "value_factor":
        return "value" in strategies or (pe is not None and 0 < pe <= 25)
    if view == "momentum_factor":
        return (rating is not None and rating >= 0.1) or (row.get("rsi") or 0) >= 55
    if view == "quality_factor":
        return "quality" in strategies or roe >= 15
    if view == "investor_screener":
        return score >= 60 and (roe >= 10 or revenue_growth > 0)
    if view == "screener_performance":
        return score >= 60
    if view == "mos_screener":
        return pe is not None and 0 < pe <= 25 and score >= 50
    if view == "common_picks":
        return len(strategies) >= 2
    if view == "guidance_positive":
        return revenue_growth > 0 and earnings_growth > 0
    if view == "guidance_negative":
        return revenue_growth < 0 or earnings_growth < 0
    if view == "multibagger":
        return score >= 70 and (revenue_growth >= 20 or earnings_growth >= 20)
    if view == "undervalued_ema":
        return trend == "Uptrend" and (row.get("sma50") or 0) > (row.get("sma200") or 0)
    if view == "growth_quality":
        return score >= 65 and roe >= 15 and revenue_growth > 5
    if view == "sme_screener":
        return row.get("marketCap") in {"Small", "Micro"}
    if view == "stocks_breakout":
        return trend == "Uptrend" and (row.get("position52w") or 0) >= 75
    if view == "chart_patterns_combo":
        return (row.get("adx") or 0) >= 20 and (row.get("rsi") or 0) >= 50
    return True


def research_stocks(
    rows: list[dict[str, Any]],
    *,
    view: str = "universe",
    query: str = "",
    cap: str = "all",
    sector: str = "all",
    strategy: str = "all",
) -> list[dict[str, Any]]:
    filtered = [row for row in rows if _view_matches(row, view)]
    filtered = filter_research_rows(filtered, query=query, cap=cap, sector=sector, strategy=strategy)
    if view == "most_traded":
        filtered.sort(key=lambda row: row.get("volume") or 0, reverse=True)
    elif view == "period_10":
        filtered.sort(
            key=lambda row: (
                row.get("technicalRating") if row.get("technicalRating") is not None else -1,
                row.get("relativeVolume") if row.get("relativeVolume") is not None else -1,
                row.get("change") if row.get("change") is not None else -999,
            ),
            reverse=True,
        )
    elif view == "period_20":
        filtered.sort(
            key=lambda row: (
                row.get("score") if row.get("score") is not None else -1,
                row.get("technicalRating") if row.get("technicalRating") is not None else -1,
                row.get("position52w") if row.get("position52w") is not None else -1,
            ),
            reverse=True,
        )
    elif view == "period_30":
        filtered.sort(
            key=lambda row: (
                row.get("fundamentalScore") if row.get("fundamentalScore") is not None else -1,
                row.get("revenueGrowth") if row.get("revenueGrowth") is not None else -999,
                row.get("earningsGrowth") if row.get("earningsGrowth") is not None else -999,
            ),
            reverse=True,
        )
    else:
        filtered.sort(key=lambda row: (row.get("score") if row.get("score") is not None else -1, row.get("symbol", "")), reverse=True)
    return [to_moneymind_stock(row) for row in filtered]


def find_research_stock(rows: list[dict[str, Any]], symbol: str) -> dict[str, Any] | None:
    wanted = symbol.strip().upper()
    for row in rows:
        if str(row.get("symbol") or "").upper() == wanted:
            return to_moneymind_stock(row)
    return None


def _sector_matches(row: dict[str, Any], sector: str) -> bool:
    value = f"{row.get('sector', '')} {row.get('industry', '')}".lower()
    aliases = {
        "banking_all": ("bank", "finance"),
        "banking_psu": ("bank", "finance"),
        "it": ("technology", "software", "communications"),
        "realestate": ("real estate",),
        "oil_gas": ("energy", "oil", "gas"),
        "banking_private": ("bank", "finance"),
        "nbfc": ("finance",),
        "pharma": ("pharma", "biotech", "health"),
        "auto": ("auto", "motor", "vehicle"),
    }
    needles = aliases.get(sector, (sector.lower(),))
    return any(needle in value for needle in needles)


def research_snapshot(rows: list[dict[str, Any]]) -> dict[str, Any]:
    scores = [row["score"] for row in rows if row.get("score") is not None]
    return {
        "dataSource": "TRADINGVIEW_PUBLIC_SCANNER",
        "researchStatus": "VERIFIED_PUBLIC_SCANNER_FIELDS" if rows else "UNAVAILABLE",
        "universeCount": len(rows),
        "lastUpdated": time.time(),
        "scoreCoverage": len(scores),
        "message": "Technical and fundamental fields are sourced from the public TradingView scanner and normalized by this app." if rows else "Research provider unavailable; no rows are fabricated.",
    }


def clear_cache() -> None:
    global _cache, _provider_retry_after
    _cache = None
    _provider_retry_after = 0.0
    _set_feed_state(
        status="UNAVAILABLE",
        source="TRADINGVIEW_PUBLIC_SCANNER",
        lastUpdated=None,
        lastError=None,
        message="Research provider has not returned a verified snapshot yet.",
    )
