# Sab Ka Saath Sab Ka Vikas / Bharat Terminal

Professional Indian market research and paper-trading terminal for NSE/BSE
instruments. It combines online read-only quotes through the user's broker API,
source-first option-chain workflows, persisted research notes, local paper
execution, and an MCP-ready read/write tool boundary without sending live
orders.

This release is intentionally **live-data honest**: it does not generate
synthetic prices and it does not claim a broker is connected without credentials
and an implemented adapter. Paper orders are filled only from an explicitly
imported snapshot and are never routed to a broker.

## Browser preview on Windows

```powershell
cd "$HOME\omnirush.ai\indian-market-terminal"
cd frontend
npm install
npm run build
cd ..
py backend\main.py
```

Open <http://127.0.0.1:8797>.

## Current scope

- Mobile-friendly **MojoChain** option panel with `Monthly Option Chain` and `PE-CE Difference` tabs.
- CSV/JSON import is validated by the backend and stored in local SQLite with a content hash, source name, source time, import time, and provenance. Required fields are `strike`, `ce_oi`, and `pe_oi`; the app calculates `PE − CE = PE OI − CE OI` and keeps missing optional values unavailable.
- Paper Lab supports deterministic BUY/SELL fills against a selected imported option snapshot, persisted cash, positions, realized P&L, order history, and idempotency keys. Short selling is disabled until contract rules and risk controls are implemented.
- Research Book stores bounded source-linked notes for later analyst and AI/MCP workflows.
- Online Data / API Configuration restores session-only Upstox, Angel One SmartAPI and DhanHQ credentials, real quote tests, and optional Upstox OAuth. Shoonya remains visible as a reserved provider but is not called until its adapter is verified.
- Online Paper Trading refreshes the connected provider quote and fills local equity paper orders from the observed online price. It never calls a broker order endpoint.
- `/api/tools` publishes a versioned, transport-neutral tool catalog. Read tools can be exposed to MCP later; `submit_paper_order` is explicitly write-classified and confirmation-gated.
- A native Android project lives in `android/`; its debug APK is produced at `android/app/build/outputs/apk/debug/app-debug.apk` after `assembleDebug`.
- The original dark trading-terminal workspace remains available through the panel library.
- Common normalized models and deterministic trade-side classification helpers.
- Broker capability matrix for Upstox, Angel One SmartAPI and Shoonya, with unknowns marked for verification instead of guessed support.
- No automatic or live order execution.

## Data-source boundary

StockMojo's published terms restrict scraping and programmatic data extraction, so
neither the browser preview nor Android app automates StockMojo requests. Use a
licensed broker/market-data export or another source you are authorised to use.
The app does not infer which expiry is monthly; verify the expiry label from the
source before using the view.

## Sab Ka Saath Sab Ka Vikas research workspace

The default browser entry now renders the Sab Ka Saath Sab Ka Vikas research
workspace. It uses public, read-only research data and does not bypass
authentication or proxy private data. The legacy clone adapter remains available
for compatibility:

- `/api/clone/ema/options` — scanner configuration and public universe metadata;
- `/api/clone/ema/search?q=...` — public instrument metadata search;
- `/api/clone/messages` — public published messages.

The adapter defaults to `https://tradebrahma.in` and can be pointed at an
authorised compatible origin with `TRADEBRAHMA_UPSTREAM_BASE`. It forwards no
authorization or cookie headers, follows no redirects, bounds query/response
sizes, and deliberately does not implement private signals, subscription,
validation, account, or scanner-execution endpoints. The UI labels itself as a
local clone and does not fabricate prices or quote charts. Use `?mode=terminal`
to open the previous Bharat Terminal / Paper Lab shell.

Run it with the normal commands above, then open <http://127.0.0.1:8797>.

## Put the research workspace online

The repository includes a production container and a Render Blueprint:

```text
Dockerfile
render.yaml
.dockerignore
```

### Render (recommended default)

1. Push this project to a Git provider.
2. In Render, choose **New → Blueprint** and select the repository.
3. Review the service named `sab-ka-saath-sab-ka-vikas`, then deploy it.
4. Render uses `/healthz` for health checks and supplies the public `PORT`.
5. Add a custom domain in Render when the service is healthy, then point its DNS
   record at the hostname Render provides.

The Blueprint uses Render's **free** web plan and sets the public-data adapter
to `https://tradebrahma.in`, so it should not require payment information. The
free filesystem is ephemeral: the existing local paper ledger can reset when
Render replaces or restarts the instance. For persistent paper notes/orders,
switch back to a paid plan with a mounted disk later. For a production domain,
replace the wildcard `ALLOWED_HOSTS` and `ALLOWED_ORIGINS` values in Render
with the exact host/origin once the domain is known, for example
`clone.example.com` and `https://clone.example.com`.

The research feed retries NSE and BSE requests independently and stores the last
verified TradingView snapshot at `RESEARCH_CACHE_PATH`. If the public provider is
temporarily unavailable, the app serves that verified cache; on a first-ever
startup it serves the clearly-labelled local clean-room snapshot instead of
returning a dashboard-wide `503`. On Oracle or another VM, set this variable to a
directory on persistent storage (for example `/data/research_cache.json`) so the
verified cache survives restarts and provider outages.

### Any Docker host

```powershell
docker build -t tradebrahma-clone .
docker run --rm -p 8797:8797 `
  -e ALLOWED_HOSTS=localhost `
  -e ALLOWED_ORIGINS=http://localhost:8797 `
  tradebrahma-clone
```

Set `TERMINAL_DB_PATH` to a mounted volume path if paper notes/orders should
survive container replacement. Do not put broker credentials or private tokens
in the image or frontend environment variables.

See [`android/README.md`](android/README.md) for the import shape and Android
Studio instructions.

## Broker integration boundary

Credentials belong in environment variables or secure local storage. The current
UI sends them only to the local backend for the session; it clears the form after
the request and the backend never returns or persists them. Never place keys in
frontend code or commit `.env` files.

### Online quote setup

1. Open **Settings → Online Data / API Configuration**.
2. Select your provider.
3. Enter the current access token/JWT and official instrument identity.
4. Click **Connect / test online quote**.
5. Open **Online Paper Trading**. Quotes refresh every 15 seconds and an order
   is filled only at the latest observed quote.

Supported read-only quote paths:

- Upstox: daily access token + official instrument key, plus localhost OAuth flow.
- Angel One SmartAPI: JWT, API key, client code, exchange, and official symbol token.
- DhanHQ: access token, client ID, exchange segment, and numeric security ID.

### Server-managed Upstox Analytics

Upstox is configured only through the deployment environment. Set
`UPSTOX_ANALYTICS_TOKEN` as a secret in Render (or in the ignored local `.env`)
and restart/redeploy the backend. The browser has no token field, the frontend
does not bundle a token, and public runtime token submission is disabled. The
Profile page shows only connection status, quote count and the last update time.
Live prices, daily changes, volumes and index quotes are then available to all
users from the server-managed read-only feed. Fundamentals and strategy scores
remain labelled as research fields until an authorised fundamentals source is
connected.

The **All NSE/BSE Stocks** tab loads the public Upstox NSE and BSE equity
instrument masters, merges cross-listed companies by ISIN, and paginates the
result. The current count is dynamic because listings and exchange groups
change; it is not limited to the eight local preview stocks. Upstox quotes are
requested only for the visible page so a full-universe view does not create
thousands of quote requests at once.

The **All Instruments** tab is the unmerged catalog at
`/api/moneymind/instruments`. It preserves every NSE/BSE master row, including
equity listings, ETFs, mutual funds, bonds, indexes, futures/options, currency
and commodity contracts. Segment, instrument class, instrument type, expiry,
strike, underlying and lot-size filters are applied server-side; quotes are
requested only for the visible page using each row's exact instrument key.

Stock detail responses now include an explicit fundamentals contract. Until an
authorised statement source is connected, the API returns `UNAVAILABLE` and
withholds revenue, EBITDA, net income and free-cash-flow values. A future feed
must provide an explicit unit; ambiguous or absurd values are rejected rather
than formatted as crores by assumption.

MoneyMind screeners and the Stock Analyzer now use the broad research feed at
`/api/moneymind/research/screener` and `/api/moneymind/research/stocks/{symbol}`.
The feed combines the public TradingView scanner for NSE and BSE listings,
including technical rating, RSI, MACD, ADX, moving averages, volume, 52-week
high/low, all-time high/low and derived distance percentages, valuation, margins,
growth, leverage and normalized revenue/net-income values. The current
public scan is dynamic; in local verification on October 24, 2026 it returned
5,465 deduplicated research rows rather than the eight-row local preview.

The implementation was informed by the MIT-licensed `ashu017/screener-mcp`
and `afthabvp/indian-market-mcp` projects and the public architecture of
`Suraj2553/india-stock-dashboard`. Their code was not copied into this project;
the compatible data contracts were reimplemented locally with explicit source
and failure labels. Screener-style statement values remain separate from
technical ratings, so unavailable metrics are shown as `—` rather than inferred.

The MoneyMind navigation also exposes the existing **Options Workspace**. It
is deliberately labelled as a local snapshot tool: it imports user-provided or
licensed CSV/JSON chains, shows Monthly Option Chain and PE–CE Difference tabs,
and does not claim to be a live option-strategy feed.

For a private server deployment, set `UPSTOX_ANALYTICS_TOKEN` in the server
environment or in the ignored root `.env` file. The backend auto-connects it on
the first MoneyMind request, so users do not need the token in their browsers.
Do not publish the token, commit `.env`, or expose the token-submission route;
the public runtime submission route is intentionally disabled. Add
authentication, rate limits, and an access policy before allowing friends to
use a remote deployment.

Example `.env` entry:

```text
UPSTOX_ANALYTICS_TOKEN=paste-your-token-locally
```

For a private LAN deployment, also set `HOST=0.0.0.0`, the server address in
`ALLOWED_HOSTS`, and the browser origin in `ALLOWED_ORIGINS`. The included
`start.bat` keeps the normal loopback defaults when `.env` is absent.

The paper account starts with ₹2,50,000 virtual cash. Short selling is disabled,
fees/slippage are zero/not supplied in this release, and every online fill stores
provider, instrument, received time, and quote ID. No live order API is called.

The architecture intentionally separates:

```text
licensed/user snapshot -> SQLite provenance store -> research + paper services
                                             \-> HTTP/MCP read tools
verified broker adapter ---------------------> future live read-only feed
```

Jugaad-Data, Tapetide, OpenBB, and broker APIs are integration choices, not
silently embedded credentials or unverified live feeds. An adapter must declare
its source, freshness, licensing boundary, and failure mode before it can feed
the terminal.

See [`docs/architecture.md`](docs/architecture.md) for the CTO-level design
and the next integration gates.

## Checks

```powershell
py -m unittest discover -s tests -v
```

The included tests cover normalization, derived aggressor classification, delta aggregation, candle formation, depth imbalance, snapshot validation and persistence, paper fills, idempotency, research provenance, API guards, and the static production shell without pretending that fixture values are live market data.
