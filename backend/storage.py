from __future__ import annotations

"""Small SQLite persistence boundary for the local-first terminal."""

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator
from uuid import uuid4

from .option_chain import imported_at


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _decimal_text(value: object | None) -> str | None:
    return None if value is None else str(value)


class Storage:
    def __init__(self, path: str | Path | None = None):
        configured = path or os.getenv("TERMINAL_DB_PATH") or (Path.home() / ".indian_market_terminal" / "terminal.sqlite3")
        self.path = Path(configured)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
        finally:
            connection.close()

    def _init_schema(self) -> None:
        with self.connection() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS snapshots (
                    id TEXT PRIMARY KEY,
                    content_hash TEXT NOT NULL UNIQUE,
                    source_name TEXT NOT NULL,
                    format TEXT NOT NULL,
                    symbol TEXT,
                    spot TEXT,
                    as_of TEXT,
                    imported_at TEXT NOT NULL,
                    provenance TEXT NOT NULL,
                    row_count INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS snapshot_rows (
                    snapshot_id TEXT NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
                    expiry TEXT,
                    strike TEXT NOT NULL,
                    ce_ltp TEXT, ce_oi INTEGER NOT NULL, ce_oi_change INTEGER,
                    ce_volume INTEGER, ce_iv TEXT,
                    pe_ltp TEXT, pe_oi INTEGER NOT NULL, pe_oi_change INTEGER,
                    pe_volume INTEGER, pe_iv TEXT,
                    PRIMARY KEY (snapshot_id, expiry, strike)
                );
                CREATE INDEX IF NOT EXISTS idx_snapshot_rows_lookup
                    ON snapshot_rows(snapshot_id, expiry, strike);
                CREATE TABLE IF NOT EXISTS research_notes (
                    id TEXT PRIMARY KEY,
                    snapshot_id TEXT REFERENCES snapshots(id) ON DELETE SET NULL,
                    symbol TEXT,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS paper_accounts (
                    id TEXT PRIMARY KEY,
                    initial_cash TEXT NOT NULL,
                    cash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS paper_orders (
                    id TEXT PRIMARY KEY,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    account_id TEXT NOT NULL REFERENCES paper_accounts(id),
                    snapshot_id TEXT NOT NULL REFERENCES snapshots(id),
                    symbol TEXT,
                    expiry TEXT,
                    strike TEXT NOT NULL,
                    option_side TEXT NOT NULL,
                    side TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    requested_price TEXT,
                    fill_price TEXT,
                    status TEXT NOT NULL,
                    fees TEXT NOT NULL,
                    source_as_of TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS paper_positions (
                    account_id TEXT NOT NULL REFERENCES paper_accounts(id),
                    contract_key TEXT NOT NULL,
                    symbol TEXT,
                    expiry TEXT,
                    strike TEXT NOT NULL,
                    option_side TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    average_price TEXT NOT NULL,
                    realized_pnl TEXT NOT NULL,
                    PRIMARY KEY (account_id, contract_key)
                );
                CREATE TABLE IF NOT EXISTS market_quotes (
                    id TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    instrument_key TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    ltp TEXT NOT NULL,
                    change_value TEXT,
                    change_percent TEXT,
                    source_as_of TEXT,
                    received_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_market_quotes_latest
                    ON market_quotes(received_at DESC);
                CREATE TABLE IF NOT EXISTS market_paper_orders (
                    id TEXT PRIMARY KEY,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    account_id TEXT NOT NULL REFERENCES paper_accounts(id),
                    quote_id TEXT NOT NULL REFERENCES market_quotes(id),
                    provider TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    instrument_key TEXT NOT NULL,
                    side TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    requested_price TEXT,
                    fill_price TEXT NOT NULL,
                    status TEXT NOT NULL,
                    fees TEXT NOT NULL,
                    source_as_of TEXT,
                    received_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS market_paper_positions (
                    account_id TEXT NOT NULL REFERENCES paper_accounts(id),
                    contract_key TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    instrument_key TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    average_price TEXT NOT NULL,
                    realized_pnl TEXT NOT NULL,
                    PRIMARY KEY (account_id, contract_key)
                );
                """
            )
            db.execute(
                "INSERT OR IGNORE INTO paper_accounts(id, initial_cash, cash, created_at) VALUES (?, ?, ?, ?)",
                ("default", "250000.00", "250000.00", _utc_now()),
            )

    @staticmethod
    def _row_to_snapshot(row: sqlite3.Row, rows: list[dict]) -> dict:
        return {
            "snapshotId": row["id"],
            "format": row["format"],
            "symbol": row["symbol"],
            "spot": float(row["spot"]) if row["spot"] is not None else None,
            "asOf": row["as_of"],
            "sourceName": row["source_name"],
            "contentHash": row["content_hash"],
            "importedAt": row["imported_at"],
            "provenance": json.loads(row["provenance"]),
            "rows": rows,
        }

    @staticmethod
    def _row_to_option(row: sqlite3.Row) -> dict:
        def number(key: str) -> int | float | None:
            value = row[key]
            if value is None:
                return None
            return int(value) if key.endswith(("_oi", "_volume")) or key.endswith("_oi_change") else float(value)

        ce_oi, pe_oi = int(row["ce_oi"]), int(row["pe_oi"])
        ce_change = int(row["ce_oi_change"]) if row["ce_oi_change"] is not None else None
        pe_change = int(row["pe_oi_change"]) if row["pe_oi_change"] is not None else None
        return {
            "expiry": row["expiry"], "strike": float(row["strike"]),
            "ceLtp": number("ce_ltp"), "ceOi": ce_oi, "ceOiChange": ce_change,
            "ceVolume": number("ce_volume"), "ceIv": number("ce_iv"),
            "peLtp": number("pe_ltp"), "peOi": pe_oi, "peOiChange": pe_change,
            "peVolume": number("pe_volume"), "peIv": number("pe_iv"),
            "peCeOiDiff": pe_oi - ce_oi,
            "peCeOiChange": None if ce_change is None or pe_change is None else pe_change - ce_change,
        }

    def save_snapshot(self, snapshot: dict, provenance: dict | None = None) -> dict:
        with self.connection() as db:
            existing = db.execute("SELECT * FROM snapshots WHERE content_hash = ?", (snapshot["contentHash"],)).fetchone()
            if existing:
                return self.get_snapshot(existing["id"])  # type: ignore[return-value]
            snapshot_id = uuid4().hex
            db.execute("BEGIN")
            try:
                db.execute(
                    "INSERT INTO snapshots VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (snapshot_id, snapshot["contentHash"], snapshot["sourceName"], snapshot["format"], snapshot.get("symbol"),
                     _decimal_text(snapshot.get("spot")), snapshot.get("asOf"), imported_at(),
                     json.dumps(provenance or {"kind": "user_import", "source": snapshot["sourceName"]}), len(snapshot["rows"])),
                )
                for item in snapshot["rows"]:
                    db.execute(
                        "INSERT INTO snapshot_rows VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (snapshot_id, item.get("expiry"), _decimal_text(item["strike"]), _decimal_text(item.get("ceLtp")), int(item["ceOi"]),
                         item.get("ceOiChange"), item.get("ceVolume"), _decimal_text(item.get("ceIv")), _decimal_text(item.get("peLtp")),
                         int(item["peOi"]), item.get("peOiChange"), item.get("peVolume"), _decimal_text(item.get("peIv"))),
                    )
                db.execute("COMMIT")
            except Exception:
                db.execute("ROLLBACK")
                raise
        return self.get_snapshot(snapshot_id)  # type: ignore[return-value]

    def list_snapshots(self) -> list[dict]:
        with self.connection() as db:
            rows = db.execute("SELECT * FROM snapshots ORDER BY imported_at DESC").fetchall()
        return [self._row_to_snapshot(row, []) for row in rows]

    def get_snapshot(self, snapshot_id: str) -> dict | None:
        with self.connection() as db:
            row = db.execute("SELECT * FROM snapshots WHERE id = ?", (snapshot_id,)).fetchone()
            if row is None:
                return None
            option_rows = db.execute("SELECT * FROM snapshot_rows WHERE snapshot_id = ? ORDER BY expiry, CAST(strike AS REAL)", (snapshot_id,)).fetchall()
        return self._row_to_snapshot(row, [self._row_to_option(item) for item in option_rows])

    def find_option(self, snapshot_id: str, expiry: str | None, strike: float, option_side: str) -> dict | None:
        column = "ce_ltp" if option_side == "CE" else "pe_ltp"
        with self.connection() as db:
            row = db.execute("SELECT * FROM snapshot_rows WHERE snapshot_id = ? AND expiry IS ? AND CAST(strike AS REAL) = ?", (snapshot_id, expiry, strike)).fetchone()
        if row is None:
            return None
        result = self._row_to_option(row)
        result["ltp"] = result["ceLtp"] if column == "ce_ltp" else result["peLtp"]
        return result

    def create_note(self, *, title: str, body: str, symbol: str | None, snapshot_id: str | None) -> dict:
        note_id = uuid4().hex
        created_at = _utc_now()
        with self.connection() as db:
            db.execute("INSERT INTO research_notes VALUES (?, ?, ?, ?, ?, ?)", (note_id, snapshot_id, symbol, title, body, created_at))
        return {"id": note_id, "snapshotId": snapshot_id, "symbol": symbol, "title": title, "body": body, "createdAt": created_at}

    def list_notes(self) -> list[dict]:
        with self.connection() as db:
            rows = db.execute("SELECT * FROM research_notes ORDER BY created_at DESC").fetchall()
        return [{"id": row["id"], "snapshotId": row["snapshot_id"], "symbol": row["symbol"], "title": row["title"], "body": row["body"], "createdAt": row["created_at"]} for row in rows]

    def account(self) -> dict:
        with self.connection() as db:
            account = db.execute("SELECT * FROM paper_accounts WHERE id = 'default'").fetchone()
            positions = db.execute("SELECT * FROM paper_positions WHERE account_id = 'default' AND quantity > 0 ORDER BY symbol, expiry, strike").fetchall()
            order_count = db.execute("SELECT COUNT(*) AS count FROM paper_orders WHERE account_id = 'default'").fetchone()["count"]
        cash = float(account["cash"])
        return {
            "accountId": account["id"], "mode": "PAPER", "initialCash": float(account["initial_cash"]), "cash": cash,
            "positions": [{"contractKey": p["contract_key"], "symbol": p["symbol"], "expiry": p["expiry"], "strike": float(p["strike"]), "optionSide": p["option_side"], "quantity": p["quantity"], "averagePrice": float(p["average_price"]), "realizedPnl": float(p["realized_pnl"])} for p in positions],
            "orderCount": order_count,
        }

    def orders(self) -> list[dict]:
        with self.connection() as db:
            rows = db.execute("SELECT * FROM paper_orders WHERE account_id = 'default' ORDER BY created_at DESC").fetchall()
        return [{"id": r["id"], "idempotencyKey": r["idempotency_key"], "snapshotId": r["snapshot_id"], "symbol": r["symbol"], "expiry": r["expiry"], "strike": float(r["strike"]), "optionSide": r["option_side"], "side": r["side"], "quantity": r["quantity"], "requestedPrice": float(r["requested_price"]) if r["requested_price"] else None, "fillPrice": float(r["fill_price"]) if r["fill_price"] else None, "status": r["status"], "fees": float(r["fees"]), "sourceAsOf": r["source_as_of"], "createdAt": r["created_at"]} for r in rows]

    def save_market_quote(self, quote: dict) -> dict:
        quote_id = uuid4().hex
        with self.connection() as db:
            db.execute(
                "INSERT INTO market_quotes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (quote_id, quote["provider"], quote["symbol"], quote["instrumentKey"], quote["exchange"], str(quote["ltp"]),
                 _decimal_text(quote.get("change")), _decimal_text(quote.get("changePercent")), quote.get("sourceAsOf"), quote["receivedAt"]),
            )
        return {**quote, "quoteId": quote_id}

    def market_account(self) -> dict:
        with self.connection() as db:
            account = db.execute("SELECT * FROM paper_accounts WHERE id = 'default'").fetchone()
            positions = db.execute("SELECT * FROM market_paper_positions WHERE account_id = 'default' AND quantity > 0 ORDER BY symbol").fetchall()
            count = db.execute("SELECT COUNT(*) AS count FROM market_paper_orders WHERE account_id = 'default'").fetchone()["count"]
        return {
            "accountId": account["id"], "mode": "PAPER_ONLINE", "initialCash": float(account["initial_cash"]), "cash": float(account["cash"]), "orderCount": count,
            "positions": [{"contractKey": row["contract_key"], "provider": row["provider"], "symbol": row["symbol"], "instrumentKey": row["instrument_key"], "quantity": row["quantity"], "averagePrice": float(row["average_price"]), "realizedPnl": float(row["realized_pnl"])} for row in positions],
        }

    def market_orders(self) -> list[dict]:
        with self.connection() as db:
            rows = db.execute("SELECT * FROM market_paper_orders WHERE account_id = 'default' ORDER BY created_at DESC").fetchall()
        return [{"id": row["id"], "idempotencyKey": row["idempotency_key"], "quoteId": row["quote_id"], "provider": row["provider"], "symbol": row["symbol"], "instrumentKey": row["instrument_key"], "side": row["side"], "quantity": row["quantity"], "requestedPrice": float(row["requested_price"]) if row["requested_price"] else None, "fillPrice": float(row["fill_price"]), "status": row["status"], "fees": float(row["fees"]), "sourceAsOf": row["source_as_of"], "receivedAt": row["received_at"], "createdAt": row["created_at"]} for row in rows]
