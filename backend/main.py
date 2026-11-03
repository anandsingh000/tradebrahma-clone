from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

try:
    from .application import TerminalApplication
    from .brokers import CAPABILITIES
    from .online import OnlineData, search_instruments
    from .online_paper import OnlinePaperEngine
    from .storage import Storage
    from .tradebrahma_adapter import TradeBrahmaAdapter, TradeBrahmaConfigurationError, TradeBrahmaUpstreamError
    from .tools import catalog
    from .fundamentals import unavailable_fundamentals
    from .instrument_universe import filter_instruments, filter_universe, load_all_instruments, load_universe, search_universe
    from .research_engine import find_research_stock, load_research_universe, research_feed_state, research_stocks, research_snapshot
    from .research_agents import public_status as research_agents_status, run_scan_now, start_scan
    from .stock_analyzer import load_stock_analysis
    from .moneymind import MARKET_INDEX_LABELS, apply_live_market_quotes, apply_live_quotes, dashboard_snapshot, market_snapshot, search as moneymind_search, stock as moneymind_stock, stocks as moneymind_stocks, universe_symbols
    from .upstox_analytics import UpstoxAnalyticsData
except ImportError:  # ``py backend/main.py`` from the project root
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from backend.application import TerminalApplication
    from backend.brokers import CAPABILITIES
    from backend.online import OnlineData, search_instruments
    from backend.online_paper import OnlinePaperEngine
    from backend.storage import Storage
    from backend.tradebrahma_adapter import TradeBrahmaAdapter, TradeBrahmaConfigurationError, TradeBrahmaUpstreamError
    from backend.tools import catalog
    from backend.fundamentals import unavailable_fundamentals
    from backend.instrument_universe import filter_instruments, filter_universe, load_all_instruments, load_universe, search_universe
    from backend.research_engine import find_research_stock, load_research_universe, research_feed_state, research_stocks, research_snapshot
    from backend.research_agents import public_status as research_agents_status, run_scan_now, start_scan
    from backend.stock_analyzer import load_stock_analysis
    from backend.moneymind import MARKET_INDEX_LABELS, apply_live_market_quotes, apply_live_quotes, dashboard_snapshot, market_snapshot, search as moneymind_search, stock as moneymind_stock, stocks as moneymind_stocks, universe_symbols
    from backend.upstox_analytics import UpstoxAnalyticsData

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PORT = 8797


def _read_local_env(path: Path) -> dict[str, str]:
    """Read only simple KEY=VALUE entries from the ignored local .env file.

    This keeps the token out of source control without adding a runtime
    dependency. Process environment variables always take precedence.
    """

    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
            if value[:1] in {"'", '"'} and value[-1:] == value[:1]:
                value = value[1:-1]
            if key and value:
                values[key] = value
    except OSError:
        return {}
    return values


LOCAL_ENV = _read_local_env(ROOT / ".env")


def configured_secret(name: str) -> str:
    return (os.getenv(name) or LOCAL_ENV.get(name) or "").strip()


def configured_value(name: str, default: str) -> str:
    return (os.getenv(name) or LOCAL_ENV.get(name) or default).strip()


def configured_port() -> int:
    raw = configured_value("PORT", str(DEFAULT_PORT))
    try:
        port = int(raw)
    except ValueError as exc:
        raise RuntimeError("PORT must be a valid integer.") from exc
    if not 1 <= port <= 65535:
        raise RuntimeError("PORT must be between 1 and 65535.")
    return port


def configured_list(name: str, fallback: set[str]) -> set[str]:
    raw = os.getenv(name) or LOCAL_ENV.get(name)
    if raw is None:
        return set(fallback)
    values = {value.strip() for value in raw.split(",") if value.strip()}
    return values or set(fallback)


PORT = configured_port()
BIND_HOST = configured_value("HOST", "127.0.0.1") or "127.0.0.1"
MAX_REQUEST_BYTES = 6 * 1024 * 1024
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]", "::1"}
LOCAL_ORIGINS = {
    f"http://{host}:{port}"
    for host in ("127.0.0.1", "localhost", "[::1]")
    for port in {DEFAULT_PORT, PORT, 5173}
} | {"http://[::1]"}
ALLOWED_HOSTS = configured_list("ALLOWED_HOSTS", LOCAL_HOSTS)
ALLOWED_ORIGINS = configured_list("ALLOWED_ORIGINS", LOCAL_ORIGINS)
logger = logging.getLogger("indian_market_terminal")

store = Storage()
service = TerminalApplication(store)
online = OnlineData()
online_paper = OnlinePaperEngine(store)
tradebrahma = TradeBrahmaAdapter()
upstox_analytics = UpstoxAnalyticsData()
SERVER_UPSTOX_ANALYTICS_TOKEN = configured_secret("UPSTOX_ANALYTICS_TOKEN")
if SERVER_UPSTOX_ANALYTICS_TOKEN:
    # Configure only in memory. The first MoneyMind request performs the
    # network validation and quote refresh, so importing the app stays cheap.
    upstox_analytics.configure(SERVER_UPSTOX_ANALYTICS_TOKEN)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


def state() -> dict:
    current = online.public_state()
    base = service.state()
    if current["status"] == "CONNECTED":
        base.update({"mode": "PAPER_LAB+ONLINE_QUOTES", "broker": current["provider"], "instrument": current["instrument"], "last_update": current["lastUpdate"], "message": current["message"]})
    return {**base, "capabilities": CAPABILITIES, "online": current}


def valid_host(host: str | None) -> bool:
    if not host:
        return False
    if "*" in ALLOWED_HOSTS:
        return True
    hostname = host.split("]", 1)[0] + "]" if host.startswith("[") else host.split(":", 1)[0]
    return hostname.lower() in ALLOWED_HOSTS


def valid_origin(origin: str | None) -> bool:
    if "*" in ALLOWED_ORIGINS:
        return bool(origin)
    return origin in ALLOWED_ORIGINS


def authorize_write(request: Request) -> None:
    """Require an explicit local capability for state-changing requests.

    Deployments can set PAPER_WRITE_TOKEN.  Without one, the browser sends the
    deliberately scoped local-paper-lab capability.  The server still binds to
    loopback by default and never accepts broker credentials from this API.
    """
    expected = os.getenv("PAPER_WRITE_TOKEN") or "local-paper-lab-v1"
    if request.headers.get("x-lab-write-token") != expected:
        raise PermissionError("Write capability missing. Confirm the local paper-lab action.")


async def json_body(request: Request) -> dict:
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_REQUEST_BYTES:
        raise ValueError("Request is too large.")
    raw = await request.body()
    if len(raw) > MAX_REQUEST_BYTES:
        raise ValueError("Request is too large.")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Request body must be valid JSON.") from exc
    if not isinstance(parsed, dict):
        raise ValueError("Request body must be a JSON object.")
    return parsed


@app.middleware("http")
async def local_guard(request: Request, call_next):
    if not valid_host(request.headers.get("host")):
        return JSONResponse({"detail": "Invalid host"}, status_code=400)
    if request.method in {"POST", "PUT", "PATCH"}:
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_REQUEST_BYTES:
            return JSONResponse({"detail": "Request is too large"}, status_code=413)
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


@app.get("/api/state")
async def api_state():
    return state()


@app.get("/api/capabilities")
async def api_capabilities():
    return {"capabilities": CAPABILITIES}


@app.get("/api/tools")
async def api_tools():
    return {"tools": catalog(), "transport": "HTTP-ready; MCP adapter intentionally separate"}


@app.get("/healthz")
async def healthz():
    """Lightweight platform health check; it does not call the upstream site."""
    return {"status": "ok", "service": "sab-ka-saath-sab-ka-vikas"}


@app.get("/api/online/state")
async def api_online_state():
    return online.public_state()


@app.get("/api/instruments")
async def api_instruments(request: Request):
    query = request.query_params.get("q", "")
    exchange = request.query_params.get("exchange", "NSE")
    try:
        instruments = await search_instruments(query, exchange)
        return {"instruments": instruments, "message": "Official Angel instrument master results."}
    except ValueError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)


def clone_upstream_error(exc: TradeBrahmaConfigurationError | TradeBrahmaUpstreamError) -> JSONResponse:
    """Keep upstream failures explicit without reflecting upstream response bodies."""

    if isinstance(exc, TradeBrahmaConfigurationError):
        return JSONResponse(
            {"detail": str(exc), "source": "tradebrahma", "code": "upstream_configuration"},
            status_code=503,
        )
    return JSONResponse(
        {"detail": exc.detail, "source": "tradebrahma", "code": exc.code},
        status_code=exc.status_code,
    )


def ensure_server_upstox_token() -> dict:
    """Attach the ignored server token when no session token is connected."""

    current = upstox_analytics.public_state()
    token = configured_secret("UPSTOX_ANALYTICS_TOKEN")
    if token and current.get("provider") is None:
        upstox_analytics.configure(token)
        current = upstox_analytics.public_state()
    return current


async def enrich_moneymind(
    rows: list[dict],
    market: dict | None = None,
    *,
    include_indices: bool = False,
) -> tuple[list[dict], dict | None, dict, str | None]:
    """Overlay session-only Upstox quotes while keeping local research explicit."""

    state = ensure_server_upstox_token()
    if state["status"] == "NOT_CONNECTED":
        return rows, market, state, None
    try:
        instrument_map = {
            str(row["symbol"]): str(row["instrumentKey"])
            for row in rows
            if isinstance(row.get("instrumentKey"), str) and row["instrumentKey"].strip()
        }
        live = await upstox_analytics.refresh(
            [row["symbol"] for row in rows],
            list(MARKET_INDEX_LABELS) if include_indices else [],
            instrument_map,
        )
        live_rows = apply_live_quotes(rows, live["stocks"])
        live_market = apply_live_market_quotes(market, live["tickers"]) if market is not None else None
        return live_rows, live_market, upstox_analytics.public_state(), None
    except ValueError as exc:
        return rows, market, upstox_analytics.public_state(), str(exc)


async def enrich_instrument_rows(rows: list[dict]) -> tuple[list[dict], dict, str | None]:
    """Overlay visible-page quotes using each row's exact instrument key."""

    state = ensure_server_upstox_token()
    result = [dict(row) | {"isLive": False} for row in rows]
    if state["status"] == "NOT_CONNECTED" or not rows:
        return result, state, None
    try:
        keys = list(dict.fromkeys(str(row.get("instrumentKey") or "").strip() for row in rows if row.get("instrumentKey")))
        live = await upstox_analytics.refresh(keys, [], {key: key for key in keys})
        for row in result:
            key = str(row.get("instrumentKey") or "").strip().upper()
            quote = live["stocks"].get(key)
            if not quote:
                continue
            row["isLive"] = True
            row["price"] = quote.get("ltp")
            row["change"] = quote.get("changePercent")
            row["liveVolume"] = quote.get("volume")
            row["quoteReceivedAt"] = quote.get("receivedAt")
            row["previousClose"] = quote.get("previousClose")
            row["yearHigh"] = quote.get("yearHigh")
            row["yearLow"] = quote.get("yearLow")
        return result, upstox_analytics.public_state(), None
    except ValueError as exc:
        return result, upstox_analytics.public_state(), str(exc)


async def attach_research_levels(rows: list[dict]) -> list[dict]:
    """Add verified research range fields to visible instrument-master rows.

    The instrument master covers many contracts that have no stock research row.
    Matching symbols receive the public scanner's price/range context; unmatched
    contracts keep those fields unavailable rather than inheriting a guess.
    """

    symbols = {str(row.get("symbol") or "").strip().upper() for row in rows if row.get("symbol")}
    if not symbols:
        return rows
    try:
        research_rows = await load_research_universe()
    except Exception:
        return rows
    by_symbol = {
        str(row.get("symbol") or "").strip().upper(): row
        for row in research_rows
        if str(row.get("symbol") or "").strip().upper() in symbols
    }
    if not by_symbol:
        return rows
    result: list[dict] = []
    for source in rows:
        row = dict(source)
        research = by_symbol.get(str(row.get("symbol") or "").strip().upper())
        if research:
            row["researchPrice"] = research.get("price")
            for key in (
                "high52",
                "low52",
                "allTimeHigh",
                "allTimeLow",
                "percentBelowAllTimeHigh",
                "percentAboveAllTimeLow",
                "valuationStatus",
            ):
                if row.get(key) is None:
                    row[key] = research.get(key)
        result.append(row)
    return result


def mark_moneymind_source(payload: dict, state: dict, error: str | None = None, *, has_live_data: bool = False) -> dict:
    """Add a truthful source marker to a MoneyMind response."""

    payload["onlineState"] = state
    if error:
        payload["dataSource"] = "UPSTOX_ERROR_FALLBACK_LOCAL"
        payload["isLive"] = False
        payload["liveError"] = error
    elif state.get("status") == "CONNECTED" and has_live_data:
        payload["dataSource"] = "UPSTOX_ANALYTICS_LIVE_QUOTES_PLUS_LOCAL_RESEARCH"
        payload["isLive"] = True
    elif state.get("status") == "CONNECTED":
        payload["dataSource"] = "UPSTOX_CONNECTED_NO_MATCHING_QUOTE"
        payload["isLive"] = False
    return payload


def directory_row_to_stock(row: dict) -> dict:
    """Adapt a public instrument row for screener/search fallback rendering.

    The instrument master supplies identity and, when configured, live quote
    fields. It does not supply research scores, so those fields stay explicitly
    unavailable instead of being copied from another company.
    """

    return {
        "symbol": row.get("symbol"),
        "name": row.get("name") or row.get("symbol"),
        "sector": "Unknown",
        "industry": "Unknown",
        "marketCap": "Unknown",
        "score": 0,
        "signal": "UNAVAILABLE",
        "price": row.get("price"),
        "change": row.get("change"),
        "pe": None,
        "forwardPe": None,
        "eps": None,
        "roe": None,
        "revenueGrowth": None,
        "earningsGrowth": None,
        "rsi": 0,
        "adx": 0,
        "volume": 0,
        "actualVolume": row.get("liveVolume"),
        "trend": "Unavailable",
        "strategies": [],
        "stopLoss": None,
        "target": None,
        "high52": row.get("high52"),
        "low52": row.get("low52"),
        "isLive": bool(row.get("isLive")),
        "liveVolume": row.get("liveVolume"),
        "quoteReceivedAt": row.get("quoteReceivedAt"),
        "instrumentKey": row.get("instrumentKey"),
        "dataSource": row.get("dataSource") or "UPSTOX_PUBLIC_INSTRUMENT_MASTER",
        "researchStatus": "UNAVAILABLE",
        "fundamentals": unavailable_fundamentals(),
    }


async def fallback_directory_stocks(query: str) -> tuple[list[dict], dict, str | None]:
    """Find and quote public instruments when TradingView research is blocked."""

    try:
        directory_rows = await search_universe(query, 50)
    except ValueError as exc:
        return [], ensure_server_upstox_token(), str(exc)
    if not directory_rows:
        return [], ensure_server_upstox_token(), None
    quoted, _, state, error = await enrich_moneymind(directory_rows)
    return [directory_row_to_stock(row) for row in quoted], state, error


# These routes intentionally cover only fixed, unauthenticated public resources
# from the upstream adapter.  No request headers (especially Authorization or
# cookies) are passed through, and there is no route for scanner execution,
# account data, subscriptions, or any other private endpoint.
@app.get("/api/clone/ema/options")
@app.get("/api/clone/ema-scanner/options")
@app.get("/api/clone/ema-scanner-1210/options")
async def api_clone_ema_options():
    try:
        return await tradebrahma.ema_scanner_options()
    except (TradeBrahmaConfigurationError, TradeBrahmaUpstreamError) as exc:
        return clone_upstream_error(exc)


@app.get("/api/clone/ema/search")
@app.get("/api/clone/ema/instruments/search")
@app.get("/api/clone/ema-scanner/search")
@app.get("/api/clone/ema-scanner/instruments/search")
@app.get("/api/clone/ema-scanner-1210/search")
async def api_clone_ema_search(
    q: str = Query(..., min_length=1, max_length=64),
    limit: int = Query(25, ge=1, le=50),
):
    try:
        return await tradebrahma.search_ema_instruments(q, limit)
    except (TradeBrahmaConfigurationError, TradeBrahmaUpstreamError) as exc:
        return clone_upstream_error(exc)
    except ValueError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)


@app.get("/api/clone/messages")
async def api_clone_messages(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=10_000),
):
    try:
        return await tradebrahma.public_messages(limit, offset)
    except (TradeBrahmaConfigurationError, TradeBrahmaUpstreamError) as exc:
        return clone_upstream_error(exc)
    except ValueError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)


@app.get("/api/online/quote")
async def api_online_quote():
    if online.public_state()["status"] == "NOT_CONNECTED":
        return JSONResponse({"detail": "Connect an online provider first."}, status_code=409)
    try:
        await online.refresh()
        return online.public_state()
    except ValueError as exc:
        return JSONResponse({"detail": str(exc), "state": online.public_state()}, status_code=502)


@app.get("/api/moneymind/upstox/state")
async def api_moneymind_upstox_state():
    return ensure_server_upstox_token()


@app.post("/api/moneymind/upstox/connect")
async def api_moneymind_upstox_connect(request: Request):
    return JSONResponse(
        {
            "detail": "Upstox is server-managed. Set UPSTOX_ANALYTICS_TOKEN in the deployment environment; browser token submission is disabled.",
            "state": ensure_server_upstox_token(),
        },
        status_code=410,
    )


@app.post("/api/moneymind/upstox/disconnect")
async def api_moneymind_upstox_disconnect(request: Request):
    return JSONResponse(
        {
            "detail": "Upstox is server-managed. Remove or rotate UPSTOX_ANALYTICS_TOKEN in the deployment environment.",
            "state": ensure_server_upstox_token(),
        },
        status_code=410,
    )


@app.get("/api/moneymind/dashboard")
async def api_moneymind_dashboard():
    snapshot = dashboard_snapshot()
    try:
        universe = await load_universe()
        snapshot["universeCount"] = len(universe)
        snapshot["universeSource"] = "UPSTOX_PUBLIC_INSTRUMENT_MASTER"
    except ValueError:
        snapshot["universeSource"] = "LOCAL_CLEAN_ROOM_DATASET"
    rows, market, state, error = await enrich_moneymind(snapshot["stocks"], snapshot["market"], include_indices=True)
    snapshot["stocks"] = rows
    snapshot["market"] = market or snapshot["market"]
    snapshot["market"] = mark_moneymind_source(
        snapshot["market"],
        state,
        error,
        has_live_data=any(row.get("isLive") for row in rows) or any(ticker.get("isLive") for ticker in snapshot["market"].get("tickers", [])),
    )
    if not error and state.get("status") == "CONNECTED":
        snapshot["market"]["lastUpdated"] = state.get("lastUpdate") or snapshot["market"]["lastUpdated"]
    return snapshot


@app.get("/api/moneymind/market")
async def api_moneymind_market():
    snapshot = market_snapshot()
    _, market, state, error = await enrich_moneymind([], snapshot, include_indices=True)
    snapshot = market or snapshot
    snapshot = mark_moneymind_source(snapshot, state, error, has_live_data=any(ticker.get("isLive") for ticker in snapshot.get("tickers", [])))
    if not error and state.get("status") == "CONNECTED":
        snapshot["lastUpdated"] = state.get("lastUpdate") or snapshot["lastUpdated"]
    return snapshot


@app.get("/api/moneymind/screener")
async def api_moneymind_screener(
    view: str = Query("sector_screener", min_length=1, max_length=64),
    query: str = Query("", max_length=80),
    cap: str = Query("all", max_length=16),
    sector: str = Query("all", max_length=32),
    strategy: str = Query("all", max_length=32),
):
    try:
        rows = moneymind_stocks(view=view, query=query, cap=cap, sector=sector, strategy=strategy)
        rows, _, state, error = await enrich_moneymind(rows)
        payload = {
            "view": view,
            "rows": rows,
            "count": len(rows),
            "lastUpdated": market_snapshot()["lastUpdated"],
            "dataSource": "LOCAL_CLEAN_ROOM_DATASET",
            "isLive": False,
        }
        payload = mark_moneymind_source(payload, state, error, has_live_data=any(row.get("isLive") for row in rows))
        if not error and state.get("status") == "CONNECTED":
            payload["lastUpdated"] = state.get("lastUpdate") or payload["lastUpdated"]
        return payload
    except ValueError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)


@app.get("/api/moneymind/search")
async def api_moneymind_search(q: str = Query("", max_length=80)):
    rows = moneymind_search(q)
    if len(rows) < 5 and len(q.strip()) >= 2:
        try:
            dynamic_rows = await search_universe(q, 25)
            known = {row["symbol"] for row in rows}
            rows.extend(row for row in dynamic_rows if row["symbol"] not in known)
        except ValueError:
            pass
    rows = rows[:25]
    rows, _, state, error = await enrich_moneymind(rows)
    payload = {
        "query": q,
        "rows": rows,
        "count": len(rows),
        "lastUpdated": market_snapshot()["lastUpdated"],
        "dataSource": "LOCAL_CLEAN_ROOM_DATASET",
        "isLive": False,
    }
    payload = mark_moneymind_source(payload, state, error, has_live_data=any(row.get("isLive") for row in rows))
    if not error and state.get("status") == "CONNECTED":
        payload["lastUpdated"] = state.get("lastUpdate") or payload["lastUpdated"]
    return payload


@app.get("/api/moneymind/research/screener")
async def api_moneymind_research_screener(
    view: str = Query("sector_screener", min_length=1, max_length=64),
    query: str = Query("", max_length=80),
    cap: str = Query("all", max_length=16),
    sector: str = Query("all", max_length=32),
    strategy: str = Query("all", max_length=32),
):
    try:
        universe = await load_research_universe()
    except Exception as exc:
        return JSONResponse({"detail": f"Research provider unavailable: {exc}"}, status_code=503)
    if not universe:
        feed = research_feed_state()
        fallback = moneymind_stocks(view=view, query=query, cap=cap, sector=sector, strategy=strategy)
        quote_state = ensure_server_upstox_token()
        quote_error: str | None = None
        if not fallback and query.strip():
            fallback, quote_state, quote_error = await fallback_directory_stocks(query)
        if fallback and not all(row.get("dataSource") == "UPSTOX_PUBLIC_INSTRUMENT_MASTER" for row in fallback):
            fallback, _, quote_state, quote_error = await enrich_moneymind(fallback)
        if fallback:
            has_live_rows = any(row.get("isLive") for row in fallback)
            has_research_rows = any(row.get("dataSource") != "UPSTOX_PUBLIC_INSTRUMENT_MASTER" for row in fallback)
            payload = {
                "view": view,
                "rows": fallback,
                "count": len(fallback),
                "universeCount": len(fallback),
                "lastUpdated": market_snapshot()["lastUpdated"],
                "dataSource": "LOCAL_CLEAN_ROOM_DATASET",
                "researchStatus": "LOCAL_FALLBACK",
                "isLive": False,
                "liveError": quote_error or feed.get("lastError"),
                "message": (
                    "Live Upstox quotes are shown; verified research provider is temporarily unavailable, so research fields use the local snapshot."
                    if has_live_rows and has_research_rows
                    else "Live Upstox quotes and the public NSE/BSE instrument directory are available; verified research fields are unavailable."
                    if has_live_rows
                    else feed.get("message") or "Research provider unavailable; showing the local clean-room snapshot."
                ),
            }
            return mark_moneymind_source(
                payload,
                quote_state,
                quote_error,
                has_live_data=has_live_rows,
            )
        return JSONResponse({"detail": feed.get("message") or "Research provider returned no verified rows."}, status_code=503)
    rows = research_stocks(universe, view=view, query=query, cap=cap, sector=sector, strategy=strategy)
    feed = research_feed_state()
    is_cached = feed.get("status") == "STALE_CACHE"
    payload = {
        "view": view,
        "rows": rows,
        "count": len(rows),
        "universeCount": len(universe),
        "lastUpdated": market_snapshot()["lastUpdated"],
        "dataSource": feed.get("source") or "TRADINGVIEW_PUBLIC_SCANNER",
        "researchStatus": "STALE_VERIFIED_PUBLIC_SCANNER_FIELDS" if is_cached else "VERIFIED_PUBLIC_SCANNER_FIELDS",
        "isLive": False,
        "liveError": feed.get("lastError"),
        "message": feed.get("message") or "Technical ratings, indicators and public fundamental fields are loaded across the broad NSE research universe.",
    }
    return payload


@app.get("/api/moneymind/research/search")
async def api_moneymind_research_search(q: str = Query("", min_length=2, max_length=80)):
    try:
        universe = await load_research_universe()
    except Exception as exc:
        return JSONResponse({"detail": f"Research provider unavailable: {exc}"}, status_code=503)
    if not universe:
        feed = research_feed_state()
        fallback = moneymind_search(q)[:25]
        directory_fallback, quote_state, quote_error = await fallback_directory_stocks(q)
        by_symbol = {str(row.get("symbol") or "").upper(): row for row in fallback}
        for row in directory_fallback:
            by_symbol.setdefault(str(row.get("symbol") or "").upper(), row)
        fallback = list(by_symbol.values())[:25]
        if fallback and any(not row.get("isLive") for row in fallback if row.get("symbol") in by_symbol):
            fallback, _, quote_state, quote_error = await enrich_moneymind(fallback)
        return {
            "query": q,
            "rows": fallback,
            "count": len(fallback),
            "universeCount": len(fallback),
            "dataSource": "UPSTOX_ANALYTICS_LIVE_QUOTES_PLUS_PUBLIC_INSTRUMENT_MASTER" if any(row.get("isLive") for row in fallback) else "LOCAL_CLEAN_ROOM_DATASET",
            "researchStatus": "LOCAL_FALLBACK",
            "isLive": any(row.get("isLive") for row in fallback),
            "liveError": quote_error or feed.get("lastError"),
            "message": (
                "Live Upstox quotes and the public NSE/BSE instrument directory are available; "
                "verified research fields are unavailable."
                if any(row.get("isLive") for row in fallback)
                else feed.get("message") or "Research provider unavailable; showing the public NSE/BSE instrument directory."
            ),
        }
    rows = research_stocks(universe, view="analyzer", query=q)[:25]
    if not rows:
        directory_rows, quote_state, quote_error = await fallback_directory_stocks(q)
        if directory_rows:
            return {
                "query": q,
                "rows": directory_rows[:25],
                "count": min(len(directory_rows), 25),
                "universeCount": len(directory_rows),
                "dataSource": "UPSTOX_ANALYTICS_LIVE_QUOTES_PLUS_PUBLIC_INSTRUMENT_MASTER" if any(row.get("isLive") for row in directory_rows) else "UPSTOX_PUBLIC_INSTRUMENT_MASTER",
                "researchStatus": "UNAVAILABLE",
                "isLive": any(row.get("isLive") for row in directory_rows),
                "liveError": quote_error,
                "message": (
                    "Live Upstox quote and public NSE/BSE instrument directory result; "
                    "verified research fields are unavailable."
                    if any(row.get("isLive") for row in directory_rows)
                    else "No verified research row matched; showing the public NSE/BSE instrument directory."
                ),
                "onlineState": quote_state,
            }
    feed = research_feed_state()
    return {
        "query": q,
        "rows": rows,
        "count": len(rows),
        "universeCount": len(universe),
        "dataSource": feed.get("source") or "TRADINGVIEW_PUBLIC_SCANNER",
        "researchStatus": "STALE_VERIFIED_PUBLIC_SCANNER_FIELDS" if feed.get("status") == "STALE_CACHE" else "VERIFIED_PUBLIC_SCANNER_FIELDS",
        "message": feed.get("message") or "Technical and fundamental fields are loaded from the public TradingView scanner.",
    }


@app.get("/api/moneymind/agents/status")
async def api_moneymind_agents_status():
    return research_agents_status()


@app.post("/api/moneymind/agents/scan")
async def api_moneymind_agents_scan(force: bool = Query(False)):
    return await start_scan(force=force)


@app.get("/api/moneymind/research/stocks/{symbol}")
async def api_moneymind_research_stock(symbol: str, fresh: bool = Query(False)):
    feed_before = research_feed_state()
    provider_known_down = feed_before.get("status") == "UNAVAILABLE" and feed_before.get("lastError")
    if fresh and not provider_known_down:
        await run_scan_now(force=True)
    feed_after = research_feed_state()
    if feed_after.get("status") == "UNAVAILABLE" and feed_after.get("lastError"):
        universe = []
    else:
        try:
            universe = await load_research_universe()
        except Exception as exc:
            return JSONResponse({"detail": f"Research provider unavailable: {exc}"}, status_code=503)
    row = find_research_stock(universe, symbol)
    if row is not None:
        analysis = await load_stock_analysis(row)
        return {
            "stock": row,
            "analysis": analysis,
            "lastUpdated": market_snapshot()["lastUpdated"],
            "dataSource": "TRADINGVIEW_PUBLIC_SCANNER",
            "researchStatus": "VERIFIED_PUBLIC_SCANNER_FIELDS",
            "isLive": False,
        }
    fallback = moneymind_stock(symbol)
    if fallback is None:
        try:
            directory_rows = await search_universe(symbol, 5)
        except ValueError:
            directory_rows = []
        exact = next((row for row in directory_rows if str(row.get("symbol") or "").upper() == symbol.upper()), None)
        if exact is None:
            return JSONResponse({"detail": "Stock not found"}, status_code=404)
        quoted, _, state, error = await enrich_moneymind([exact])
        return {
            "stock": directory_row_to_stock(quoted[0]),
            "lastUpdated": market_snapshot()["lastUpdated"],
            "dataSource": "UPSTOX_ANALYTICS_LIVE_QUOTES_PLUS_PUBLIC_INSTRUMENT_MASTER" if quoted[0].get("isLive") else "UPSTOX_PUBLIC_INSTRUMENT_MASTER",
            "researchStatus": "UNAVAILABLE",
            "isLive": bool(quoted[0].get("isLive")),
            "liveError": error,
            "message": "Technical and fundamental research is unavailable for this instrument; live quote identity is shown from the public instrument master.",
        }
    fallback["fundamentals"] = unavailable_fundamentals()
    quoted, _, state, error = await enrich_moneymind([fallback])
    payload = {
        "stock": quoted[0],
        "lastUpdated": market_snapshot()["lastUpdated"],
        "dataSource": "LOCAL_CLEAN_ROOM_DATASET",
        "researchStatus": "UNAVAILABLE",
        "isLive": False,
    }
    return mark_moneymind_source(payload, state, error, has_live_data=bool(quoted[0].get("isLive")))


@app.get("/api/moneymind/universe")
async def api_moneymind_universe(
    q: str = Query("", max_length=80),
    exchange: str = Query("all", max_length=8),
    page: int = Query(1, ge=1, le=10_000),
    page_size: int = Query(50, ge=1, le=100),
):
    try:
        universe = await load_universe()
    except ValueError as exc:
        return JSONResponse({"detail": str(exc), "rows": [], "count": 0, "total": 0}, status_code=503)
    filtered = filter_universe(universe, q, exchange)
    total = len(filtered)
    start = (page - 1) * page_size
    rows = filtered[start : start + page_size]
    rows, _, state, error = await enrich_moneymind(rows)
    rows = await attach_research_levels(rows)
    payload = {
        "query": q,
        "exchange": exchange.upper(),
        "rows": rows,
        "count": len(rows),
        "total": total,
        "page": page,
        "pageSize": page_size,
        "universeCount": len(universe),
        "lastUpdated": market_snapshot()["lastUpdated"],
        "dataSource": "UPSTOX_PUBLIC_INSTRUMENT_MASTER",
        "isLive": False,
    }
    payload = mark_moneymind_source(payload, state, error, has_live_data=any(row.get("isLive") for row in rows))
    if not error:
        payload["dataSource"] = "UPSTOX_ANALYTICS_LIVE_QUOTES_PLUS_PUBLIC_INSTRUMENT_MASTER" if payload["isLive"] else "UPSTOX_PUBLIC_INSTRUMENT_MASTER"
    if not error and state.get("status") == "CONNECTED":
        payload["lastUpdated"] = state.get("lastUpdate") or payload["lastUpdated"]
    return payload


@app.get("/api/moneymind/instruments")
async def api_moneymind_instruments(
    q: str = Query("", max_length=100),
    exchange: str = Query("all", max_length=8),
    segment: str = Query("all", max_length=24),
    category: str = Query("all", max_length=24),
    instrument_type: str = Query("all", max_length=16),
    page: int = Query(1, ge=1, le=10_000),
    page_size: int = Query(50, ge=1, le=100),
):
    try:
        catalog = await load_all_instruments()
    except ValueError as exc:
        return JSONResponse({"detail": str(exc), "rows": [], "count": 0, "total": 0}, status_code=503)
    filtered = filter_instruments(catalog, q, exchange, segment, category, instrument_type)
    total = len(filtered)
    start = (page - 1) * page_size
    visible = filtered[start : start + page_size]
    rows, state, error = await enrich_instrument_rows(visible)
    rows = await attach_research_levels(rows)
    payload = {
        "query": q,
        "exchange": exchange.upper(),
        "segment": segment.upper(),
        "category": category.lower(),
        "instrumentType": instrument_type.upper(),
        "rows": rows,
        "count": len(rows),
        "total": total,
        "page": page,
        "pageSize": page_size,
        "catalogCount": len(catalog),
        "availableSegments": sorted({str(row.get("segment")) for row in catalog if row.get("segment")}),
        "availableCategories": sorted({str(row.get("instrumentClass")) for row in catalog if row.get("instrumentClass")}),
        "lastUpdated": market_snapshot()["lastUpdated"],
        "dataSource": "UPSTOX_PUBLIC_INSTRUMENT_MASTER",
        "isLive": False,
    }
    payload = mark_moneymind_source(payload, state, error, has_live_data=any(row.get("isLive") for row in rows))
    if not error and state.get("status") == "CONNECTED" and payload["isLive"]:
        payload["dataSource"] = "UPSTOX_ANALYTICS_LIVE_QUOTES_PLUS_PUBLIC_INSTRUMENT_MASTER"
        payload["lastUpdated"] = state.get("lastUpdate") or payload["lastUpdated"]
    return payload


@app.get("/api/moneymind/stocks/{symbol}")
async def api_moneymind_stock(symbol: str):
    row = moneymind_stock(symbol)
    if row is None:
        try:
            matches = await search_universe(symbol, 5)
            row = next((item for item in matches if item["symbol"].upper() == symbol.upper()), None)
        except ValueError:
            row = None
    if row is None:
        return JSONResponse({"detail": "Stock not found"}, status_code=404)
    rows, _, state, error = await enrich_moneymind([row])
    rows[0]["fundamentals"] = unavailable_fundamentals()
    payload = {
        "stock": rows[0],
        "lastUpdated": market_snapshot()["lastUpdated"],
        "dataSource": "LOCAL_CLEAN_ROOM_DATASET",
        "isLive": False,
    }
    payload = mark_moneymind_source(payload, state, error, has_live_data=bool(rows[0].get("isLive")))
    if not error and state.get("status") == "CONNECTED":
        payload["lastUpdated"] = state.get("lastUpdate") or payload["lastUpdated"]
    return payload


@app.post("/api/connect")
async def api_online_connect(request: Request):
    try:
        authorize_write(request)
        payload = await json_body(request)
        online.configure(payload)
        await online.refresh()
        return {"state": online.public_state(), "paper": store.market_account()}
    except PermissionError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=403)
    except (ValueError, TypeError) as exc:
        return JSONResponse({"detail": str(exc), "state": online.public_state()}, status_code=400 if online.public_state()["status"] != "ERROR" else 502)


@app.post("/api/disconnect")
async def api_online_disconnect(request: Request):
    try:
        authorize_write(request)
        online.disconnect()
        return {"state": online.public_state()}
    except PermissionError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=403)


@app.post("/api/upstox/oauth/start")
async def api_upstox_oauth_start(request: Request):
    try:
        authorize_write(request)
        payload = await json_body(request)
        url = online.start_oauth(str(payload.get("client_id", "")), str(payload.get("client_secret", "")), str(payload.get("redirect_uri", "")), str(payload.get("instrument_key", "")))
        return {"url": url}
    except PermissionError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=403)
    except ValueError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)


@app.get("/oauth/upstox/callback")
async def upstox_oauth_callback(request: Request):
    code = request.query_params.get("code", "")
    state_value = request.query_params.get("state", "")
    try:
        await online.finish_oauth(code, state_value)
        if online.public_state()["quote"] is None and online.public_state()["instrument"]:
            await online.refresh()
        return RedirectResponse("/?upstox_oauth=success")
    except ValueError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)


@app.get("/api/snapshots")
async def api_snapshots():
    return {"snapshots": service.list_snapshots()}


@app.get("/api/snapshots/{snapshot_id}")
async def api_snapshot(snapshot_id: str):
    snapshot = service.get_snapshot(snapshot_id)
    return snapshot if snapshot else JSONResponse({"detail": "Snapshot not found"}, status_code=404)


@app.post("/api/snapshots/import")
async def api_import_snapshot(request: Request):
    try:
        authorize_write(request)
        payload = await json_body(request)
        content = payload.get("content")
        source_name = str(payload.get("sourceName", "user-import"))
        if not isinstance(content, str):
            raise ValueError("content must be a text CSV or JSON document.")
        snapshot = service.import_snapshot(content, source_name, payload.get("provenance"))
        return {"snapshot": snapshot}
    except PermissionError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=403)
    except (ValueError, TypeError) as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)


@app.get("/api/research/notes")
async def api_notes():
    return {"notes": service.notes()}


@app.post("/api/research/notes")
async def api_create_note(request: Request):
    try:
        authorize_write(request)
        note = service.create_note(await json_body(request))
        return {"note": note}
    except PermissionError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=403)
    except (ValueError, TypeError) as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)


@app.get("/api/paper/account")
async def api_paper_account():
    return {"account": store.account()}


@app.get("/api/paper/orders")
async def api_paper_orders():
    return {"orders": store.orders()}


@app.get("/api/paper/online/account")
async def api_online_paper_account():
    return {"account": store.market_account()}


@app.get("/api/paper/online/orders")
async def api_online_paper_orders():
    return {"orders": store.market_orders()}


@app.post("/api/paper/orders")
async def api_paper_order(request: Request):
    try:
        authorize_write(request)
        order = service.paper.submit(await json_body(request))
        return {"order": order, "account": store.account()}
    except PermissionError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=403)
    except (ValueError, TypeError, StopIteration) as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)


@app.post("/api/paper/online/orders")
async def api_online_paper_order(request: Request):
    try:
        authorize_write(request)
        payload = await json_body(request)
        if online.public_state()["status"] == "NOT_CONNECTED":
            raise ValueError("Connect an online provider before placing an online paper order.")
        await online.refresh()
        quote = online.quote
        if quote is None:
            raise ValueError("No online quote is available.")
        order = online_paper.submit(payload, quote)
        return {"order": order, "account": store.market_account(), "quote": quote}
    except PermissionError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=403)
    except (ValueError, TypeError, StopIteration) as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)


@app.get("/")
async def index():
    built = ROOT / "frontend" / "dist" / "index.html"
    if not built.is_file():
        return JSONResponse({"detail": "Frontend build missing. Run npm run build in frontend."}, status_code=503)
    return FileResponse(built)


# Only generated assets are exposed by the production shell. Vite serves source
# files during development and proxies /api and /ws to this process.
app.mount("/frontend/dist", StaticFiles(directory=ROOT / "frontend" / "dist", check_dir=False), name="frontend-dist")


@app.websocket("/ws/state")
async def state_socket(websocket: WebSocket):
    if not valid_host(websocket.headers.get("host")) or not valid_origin(websocket.headers.get("origin")):
        await websocket.close(code=1008)
        return
    await websocket.accept()
    try:
        await websocket.send_json({"type": "status", "state": state()})
        while True:
            await asyncio.sleep(25)
            await websocket.send_json({"type": "status", "state": state()})
    except (WebSocketDisconnect, RuntimeError):
        return


if __name__ == "__main__":
    uvicorn.run("backend.main:app", host=BIND_HOST, port=PORT, log_level="info", proxy_headers=True)
