from __future__ import annotations

"""Deterministic, single-user paper execution against an imported snapshot."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from .storage import Storage


class PaperEngine:
    def __init__(self, storage: Storage):
        self.storage = storage

    def submit(self, payload: dict) -> dict:
        snapshot_id = payload.get("snapshotId")
        expiry = payload.get("expiry")
        option_side = str(payload.get("optionSide", "")).upper()
        side = str(payload.get("side", "")).upper()
        idempotency_key = str(payload.get("idempotencyKey", "")).strip()
        if not isinstance(snapshot_id, str) or not snapshot_id:
            raise ValueError("snapshotId is required.")
        if option_side not in {"CE", "PE"}:
            raise ValueError("optionSide must be CE or PE.")
        if side not in {"BUY", "SELL"}:
            raise ValueError("side must be BUY or SELL.")
        if not idempotency_key or len(idempotency_key) > 120:
            raise ValueError("A unique idempotencyKey is required (maximum 120 characters).")
        try:
            strike = float(payload["strike"])
            quantity = int(payload["quantity"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("strike and quantity must be numeric.") from exc
        if strike <= 0 or quantity <= 0 or quantity > 1_000_000:
            raise ValueError("strike must be positive and quantity must be between 1 and 1,000,000.")
        if not isinstance(payload.get("quantity"), int) or isinstance(payload.get("quantity"), bool):
            raise ValueError("quantity must be a positive integer.")
        option = self.storage.find_option(snapshot_id, expiry, strike, option_side)
        if option is None:
            raise ValueError("The selected contract does not exist in the imported snapshot.")
        if option["ltp"] is None:
            raise ValueError("This contract has no imported LTP, so it cannot be filled.")
        try:
            fill_price = Decimal(str(option["ltp"]))
            requested = payload.get("limitPrice")
            requested_price = Decimal(str(requested)) if requested is not None else None
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("limitPrice must be a valid positive number.") from exc
        if requested_price is not None and requested_price <= 0:
            raise ValueError("limitPrice must be positive.")
        if requested_price is not None and ((side == "BUY" and requested_price < fill_price) or (side == "SELL" and requested_price > fill_price)):
            raise ValueError("The imported snapshot price does not satisfy the requested limit; no fill was created.")
        total = fill_price * quantity
        fees = Decimal("0")
        with self.storage.connection() as db:
            prior = db.execute("SELECT * FROM paper_orders WHERE idempotency_key = ?", (idempotency_key,)).fetchone()
            if prior:
                existing = next((item for item in self.storage.orders() if item["id"] == prior["id"]), None)
                if existing is not None:
                    return existing
                raise ValueError("The idempotent order exists but could not be read back.")
            snapshot = db.execute("SELECT * FROM snapshots WHERE id = ?", (snapshot_id,)).fetchone()
            account = db.execute("SELECT * FROM paper_accounts WHERE id = 'default'").fetchone()
            if snapshot is None or account is None:
                raise ValueError("Snapshot or paper account is unavailable.")
            cash = Decimal(account["cash"])
            symbol = snapshot["symbol"]
            contract_key = f"{symbol or 'UNKNOWN'}|{expiry or 'UNSPECIFIED'}|{strike:g}|{option_side}"
            position = db.execute("SELECT * FROM paper_positions WHERE account_id = 'default' AND contract_key = ?", (contract_key,)).fetchone()
            current_quantity = int(position["quantity"]) if position else 0
            if side == "BUY" and cash < total + fees:
                raise ValueError("Insufficient paper cash for this order.")
            if side == "SELL" and current_quantity < quantity:
                raise ValueError("Short selling is disabled in this first paper-lab release; sell only held quantity.")
            new_cash = cash - total - fees if side == "BUY" else cash + total - fees
            average = Decimal(position["average_price"]) if position else Decimal("0")
            realized = Decimal(position["realized_pnl"]) if position else Decimal("0")
            if side == "BUY":
                new_quantity = current_quantity + quantity
                new_average = ((average * current_quantity) + total) / new_quantity
            else:
                new_quantity = current_quantity - quantity
                new_average = average if new_quantity else Decimal("0")
                realized += (fill_price - average) * quantity
            order_id = uuid4().hex
            created_at = datetime.now(timezone.utc).isoformat()
            db.execute("BEGIN")
            try:
                db.execute("UPDATE paper_accounts SET cash = ? WHERE id = 'default'", (str(new_cash),))
                db.execute(
                    "INSERT INTO paper_orders VALUES (?, ?, 'default', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (order_id, idempotency_key, snapshot_id, symbol, expiry, str(strike), option_side, side, quantity, str(requested_price) if requested_price else None, str(fill_price), "FILLED", str(fees), snapshot["as_of"], created_at),
                )
                db.execute(
                    "INSERT INTO paper_positions VALUES ('default', ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(account_id, contract_key) DO UPDATE SET quantity=excluded.quantity, average_price=excluded.average_price, realized_pnl=excluded.realized_pnl",
                    (contract_key, symbol, expiry, str(strike), option_side, new_quantity, str(new_average), str(realized)),
                )
                db.execute("COMMIT")
            except Exception:
                db.execute("ROLLBACK")
                raise
        return next(item for item in self.storage.orders() if item["id"] == order_id)
