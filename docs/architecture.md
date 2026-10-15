# Bharat Terminal — CTO Architecture

## Product decision

Bharat Terminal is a **source-first Indian market research and paper-trading
workbench**. It has verified read-only quote paths for selected broker APIs, but
it is not a live broker terminal: no live order endpoint is implemented. The
application works with online quotes or licensed/user-provided snapshots while
keeping execution local and paper-only.

## What was merged conceptually

| Source project | Adopted idea | Boundary in Bharat Terminal |
|---|---|---|
| Foursight | Friendly NSE paper-trading workflow, watchlists, P&L mindset | Paper Lab, not a copied backend or live-data claim |
| IndianStockTerminal | Technical/fundamental/quant research modules | Future provider-backed research services |
| Jugaad-Data | Indian exchange-oriented historical ingestion | Adapter only; response dates and holidays must be validated |
| Tapetide MCP | AI-friendly Indian stock research tools | Versioned `/api/tools` contract; future MCP transport |
| OpenBB | Provider/plugin and normalized research architecture | Future provider adapters, not a forced dependency in the local slice |

## Runtime boundaries

```text
React/Vite terminal
       |
       | HTTP + status WebSocket, loopback only
       v
FastAPI transport
       |
       v
Application services
  ├── snapshot import + provenance
  ├── paper execution ledger
  ├── research notes
  └── versioned tool catalog
       |
       v
SQLite local store + session-only online provider credentials
```

The frontend is never authoritative for prices, OI totals, order state, or
provenance. It may preflight an import for usability, but the backend parses and
stores the accepted snapshot.

## Paper execution model

1. A user imports a CSV/JSON snapshot.
2. The backend validates required fields, duplicate strikes, numeric ranges,
   missing optional values, and row/file limits.
3. The raw-content SHA-256 hash makes duplicate imports idempotent.
4. A paper order selects a snapshot, expiry, strike, option side, and quantity.
5. The engine fills at the imported LTP only. Missing LTP means no fill.
6. Cash, positions, average price, realized P&L, order status, fees, source
   time, and idempotency key are persisted transactionally.
7. No order calls a broker order adapter. Short selling is rejected in this first
   release rather than silently modeling unsupported contract rules.

The current default virtual balance is ₹2,50,000. Fees and slippage are
explicitly zero/not supplied in this release and are visible as such in the
API model; they must be configured before using performance results for any
serious comparison.

## AI/MCP boundary

`backend/tools.py` defines a transport-neutral catalog:

- `list_market_snapshots`
- `get_market_snapshot`
- `list_research_notes`
- `get_paper_account`
- `list_paper_orders`
- `submit_paper_order` (write; confirmation required)

Online provider credentials are deliberately not included in tool responses.
Online quote state exposes provider, instrument, price, receipt time, and stale
boundary only.

An MCP adapter can call application services, but must not receive arbitrary SQL,
filesystem access, credentials, or a live-order capability. Tool responses must
retain source snapshot IDs and timestamps so an AI assistant can distinguish
known values from unavailable values.

## Data provider gates

Before integrating Jugaad-Data, Tapetide, OpenBB, or a broker:

1. Document the provider and licensing/redistribution terms.
2. Define freshness, timezone, symbol/ISIN, corporate-action, and holiday
   behavior.
3. Record raw-source timestamps and provider identifiers.
4. Add recorded fixtures and failure tests before enabling the provider.
5. Keep live read-only and live order permissions separate.

Jugaad-Data is useful for NSE/BSE ingestion but its responses must be checked
for the returned `DATE1` rather than trusting an HTTP 200. Tapetide's package is
a hosted MCP bridge, not a local market-data database. OpenBB supplies a strong
provider architecture but does not automatically provide complete NSE/BSE
coverage. These distinctions are product safety requirements, not optional
implementation details.

## Security posture

- Backend binds to `127.0.0.1` by default.
- Host and WebSocket origin guards are enabled.
- Mutations require the local paper-lab capability header; deployments can set
  `PAPER_WRITE_TOKEN`.
- Broker API credentials are accepted only for session-only read-only quote
  tests, never returned in public state, and never entered into browser storage.
- Request body size, labels, notes, and imported rows are bounded.
- Generated frontend assets are served from `frontend/dist`; Vite serves source
  files only in development.
- SQLite, `.env`, logs, and local data files are ignored by Git.

## Delivery sequence

### Complete

- Persistent immutable option snapshots with provenance
- Source-linked research notes
- Paper cash/position/order ledger with idempotency
- Professional terminal panels and responsive workflow
- Versioned MCP-ready tool catalog
- Backend/API/frontend baseline checks

### Next gates

1. Add a provider interface and one recorded Jugaad-Data historical adapter.
2. Add normalized daily OHLCV/fundamental records and technical services.
3. Add a verified broker read-only WebSocket adapter with stale-data states.
4. Add an MCP transport that exposes read tools first.
5. Add risk controls, fees, slippage, lot size, tick size, and expiry-aware
   derivatives rules before expanding paper execution.
6. Only after review, consider broker order intents with explicit user approval;
   no autonomous live execution is in scope.
