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
except ImportError:  # ``py backend/main.py`` from the project root
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from backend.application import TerminalApplication
    from backend.brokers import CAPABILITIES
    from backend.online import OnlineData, search_instruments
    from backend.online_paper import OnlinePaperEngine
    from backend.storage import Storage
    from backend.tradebrahma_adapter import TradeBrahmaAdapter, TradeBrahmaConfigurationError, TradeBrahmaUpstreamError
    from backend.tools import catalog

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PORT = 8797


def configured_port() -> int:
    raw = os.getenv("PORT", str(DEFAULT_PORT)).strip()
    try:
        port = int(raw)
    except ValueError as exc:
        raise RuntimeError("PORT must be a valid integer.") from exc
    if not 1 <= port <= 65535:
        raise RuntimeError("PORT must be between 1 and 65535.")
    return port


def configured_list(name: str, fallback: set[str]) -> set[str]:
    raw = os.getenv(name)
    if raw is None:
        return set(fallback)
    values = {value.strip() for value in raw.split(",") if value.strip()}
    return values or set(fallback)


PORT = configured_port()
BIND_HOST = os.getenv("HOST", "127.0.0.1").strip() or "127.0.0.1"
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
    return {"status": "ok", "service": "tradebrahma-clone"}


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
