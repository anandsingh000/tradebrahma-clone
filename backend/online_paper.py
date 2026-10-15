from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from .storage import Storage


class OnlinePaperEngine:
    """Equity paper fills against a just-observed online quote."""

    def __init__(self, storage: Storage):
        self.storage = storage

    def submit(self, payload: dict, quote: dict) -> dict:
        provider = str(quote.get("provider", ""))
        symbol = str(payload.get("symbol") or quote.get("symbol") or "").strip()
        instrument_key = str(payload.get("instrumentKey") or quote.get("instrumentKey") or "").strip()
        side = str(payload.get("side", "")).upper()
        idempotency_key = str(payload.get("idempotencyKey", "")).strip()
        if provider not in {"UPSTOX", "ANGEL_ONE", "DHANHQ"} or not symbol or not instrument_key:
            raise ValueError("A connected online quote is required.")
        if side not in {"BUY", "SELL"}:
            raise ValueError("side must be BUY or SELL.")
        if not idempotency_key or len(idempotency_key) > 120:
            raise ValueError("A unique idempotencyKey is required (maximum 120 characters).")
        quantity = payload.get("quantity")
        if isinstance(quantity, bool) or not isinstance(quantity, int) or not 1 <= quantity <= 1_000_000:
            raise ValueError("quantity must be a positive integer up to 1,000,000.")
        try:
            fill_price = Decimal(str(quote["ltp"]))
            requested = payload.get("limitPrice")
            requested_price = Decimal(str(requested)) if requested is not None else None
        except (KeyError, InvalidOperation, ValueError) as exc:
            raise ValueError("The online quote has no valid price.") from exc
        if fill_price <= 0 or (requested_price is not None and requested_price <= 0):
            raise ValueError("Prices must be positive.")
        if requested_price is not None and ((side == "BUY" and requested_price < fill_price) or (side == "SELL" and requested_price > fill_price)):
            raise ValueError("The current online quote does not satisfy the requested limit.")
        total = fill_price * quantity
        fees = Decimal("0")
        quote_record = self.storage.save_market_quote(quote)
        with self.storage.connection() as db:
            prior = db.execute("SELECT id FROM market_paper_orders WHERE idempotency_key = ?", (idempotency_key,)).fetchone()
            if prior:
                return next(order for order in self.storage.market_orders() if order["id"] == prior["id"])
            account = db.execute("SELECT * FROM paper_accounts WHERE id = 'default'").fetchone()
            contract_key = f"{provider}|{instrument_key}"
            position = db.execute("SELECT * FROM market_paper_positions WHERE account_id = 'default' AND contract_key = ?", (contract_key,)).fetchone()
            cash = Decimal(account["cash"])
            current_quantity = int(position["quantity"]) if position else 0
            if side == "BUY" and cash < total + fees:
                raise ValueError("Insufficient paper cash for this online order.")
            if side == "SELL" and current_quantity < quantity:
                raise ValueError("Short selling is disabled; sell only an online position already held.")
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
                db.execute("INSERT INTO market_paper_orders VALUES (?, ?, 'default', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (order_id, idempotency_key, quote_record["quoteId"], provider, symbol, instrument_key, side, quantity, str(requested_price) if requested_price else None, str(fill_price), "FILLED", str(fees), quote.get("sourceAsOf"), quote["receivedAt"], created_at))
                db.execute("INSERT INTO market_paper_positions VALUES ('default', ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(account_id, contract_key) DO UPDATE SET quantity=excluded.quantity, average_price=excluded.average_price, realized_pnl=excluded.realized_pnl", (contract_key, provider, symbol, instrument_key, new_quantity, str(new_average), str(realized)))
                db.execute("COMMIT")
            except Exception:
                db.execute("ROLLBACK")
                raise
        return next(order for order in self.storage.market_orders() if order["id"] == order_id)
