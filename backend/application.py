from __future__ import annotations

"""Transport-neutral application services used by HTTP and future MCP adapters."""

from .option_chain import parse_snapshot
from .paper import PaperEngine
from .storage import Storage


class TerminalApplication:
    def __init__(self, storage: Storage):
        self.storage = storage
        self.paper = PaperEngine(storage)

    def import_snapshot(self, content: str, source_name: str, provenance: dict | None = None) -> dict:
        return self.storage.save_snapshot(parse_snapshot(content, source_name), provenance)

    def list_snapshots(self) -> list[dict]:
        return self.storage.list_snapshots()

    def get_snapshot(self, snapshot_id: str) -> dict | None:
        return self.storage.get_snapshot(snapshot_id)

    def create_note(self, payload: dict) -> dict:
        title = str(payload.get("title", "")).strip()
        body = str(payload.get("body", "")).strip()
        symbol = str(payload.get("symbol", "")).strip().upper() or None
        snapshot_id = str(payload.get("snapshotId", "")).strip() or None
        if not title or len(title) > 120:
            raise ValueError("title is required and must be at most 120 characters.")
        if not body or len(body) > 10_000:
            raise ValueError("body is required and must be at most 10,000 characters.")
        if snapshot_id and self.storage.get_snapshot(snapshot_id) is None:
            raise ValueError("snapshotId does not reference an imported snapshot.")
        if symbol and len(symbol) > 40:
            raise ValueError("symbol must be at most 40 characters.")
        return self.storage.create_note(title=title, body=body, symbol=symbol, snapshot_id=snapshot_id)

    def notes(self) -> list[dict]:
        return self.storage.list_notes()

    def state(self) -> dict:
        snapshots = self.storage.list_snapshots()
        return {
            "status": "PAPER_READY",
            "mode": "PAPER_LAB",
            "broker": None,
            "instrument": snapshots[0].get("symbol") if snapshots else None,
            "last_update": snapshots[0].get("importedAt") if snapshots else None,
            "message": "Paper execution is local-only and fills only from an explicitly imported snapshot. No live feed or broker order is connected.",
            "snapshot_count": len(snapshots),
            "paper_account": self.storage.account(),
        }
