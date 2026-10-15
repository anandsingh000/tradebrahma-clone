import tempfile
import unittest
from pathlib import Path

from backend.application import TerminalApplication
from backend.online import OnlineData
from backend.online_paper import OnlinePaperEngine
from backend.storage import Storage


SAMPLE = """symbol,as_of,expiry,strike,ce_ltp,ce_oi,ce_oi_change,pe_ltp,pe_oi,pe_oi_change
NIFTY,2026-10-15T10:00:00+05:30,30-Oct-2026,25000,120.50,1000,100,95.25,1500,200
NIFTY,2026-10-15T10:00:00+05:30,30-Oct-2026,25100,80.00,500,,110.00,700,
NIFTY,2026-10-15T10:00:00+05:30,30-Oct-2026,25200,,200,,100.00,100,
"""


class OptionLabTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = TerminalApplication(Storage(Path(self.temp.name) / "lab.sqlite3"))

    def tearDown(self):
        self.temp.cleanup()

    def test_snapshot_is_persisted_with_provenance_and_missing_values(self):
        snapshot = self.app.import_snapshot(SAMPLE, "nifty.csv", {"kind": "licensed_export", "provider": "fixture"})
        self.assertEqual(snapshot["symbol"], "NIFTY")
        self.assertEqual(snapshot["rows"][0]["peCeOiDiff"], 500)
        self.assertIsNone(snapshot["rows"][1]["ceOiChange"])
        self.assertEqual(self.app.get_snapshot(snapshot["snapshotId"])["contentHash"], snapshot["contentHash"])
        duplicate = self.app.import_snapshot(SAMPLE, "renamed.csv")
        self.assertEqual(duplicate["snapshotId"], snapshot["snapshotId"])

    def test_paper_order_is_filled_and_idempotent(self):
        snapshot = self.app.import_snapshot(SAMPLE, "nifty.csv")
        payload = {"snapshotId": snapshot["snapshotId"], "expiry": "30-Oct-2026", "strike": 25000, "optionSide": "CE", "side": "BUY", "quantity": 2, "idempotencyKey": "order-1"}
        order = self.app.paper.submit(payload)
        self.assertEqual(order["status"], "FILLED")
        self.assertEqual(order["fillPrice"], 120.5)
        self.assertEqual(self.app.storage.account()["cash"], 249759.0)
        duplicate = self.app.paper.submit(payload)
        self.assertEqual(duplicate["id"], order["id"])
        self.assertEqual(self.app.storage.account()["orderCount"], 1)

    def test_short_sell_and_unpriced_contract_are_rejected(self):
        snapshot = self.app.import_snapshot(SAMPLE, "nifty.csv")
        with self.assertRaises(ValueError):
            self.app.paper.submit({"snapshotId": snapshot["snapshotId"], "expiry": "30-Oct-2026", "strike": 25200, "optionSide": "CE", "side": "BUY", "quantity": 1, "idempotencyKey": "unpriced"})
        with self.assertRaises(ValueError):
            self.app.paper.submit({"snapshotId": snapshot["snapshotId"], "expiry": "30-Oct-2026", "strike": 25000, "optionSide": "PE", "side": "SELL", "quantity": 1, "idempotencyKey": "short"})

    def test_research_note_requires_existing_snapshot(self):
        with self.assertRaises(ValueError):
            self.app.create_note({"title": "Invalid", "body": "No source", "snapshotId": "missing"})
        snapshot = self.app.import_snapshot(SAMPLE, "nifty.csv")
        note = self.app.create_note({"title": "Put build-up", "body": "Track PE OI change.", "symbol": "nifty", "snapshotId": snapshot["snapshotId"]})
        self.assertEqual(note["symbol"], "NIFTY")
        self.assertEqual(self.app.notes()[0]["snapshotId"], snapshot["snapshotId"])

    def test_online_provider_validation_and_paper_fill_use_observed_quote(self):
        online = OnlineData()
        with self.assertRaises(ValueError):
            online.configure({"provider": "UPSTOX", "access_token": "", "instrument_key": "NSE_EQ|INE002A01018"})
        configured = online.configure({"provider": "UPSTOX", "access_token": "session-token", "instrument_key": "NSE_EQ|INE002A01018"})
        self.assertEqual(configured["status"], "CONNECTING")
        quote = {"provider": "UPSTOX", "symbol": "RELIANCE", "instrumentKey": "NSE_EQ|INE002A01018", "exchange": "NSE_EQ", "ltp": 2500.0, "change": 10.0, "changePercent": 0.4, "sourceAsOf": None, "receivedAt": "2026-10-15T10:00:00+00:00"}
        engine = OnlinePaperEngine(self.app.storage)
        order = engine.submit({"symbol": "RELIANCE", "instrumentKey": quote["instrumentKey"], "side": "BUY", "quantity": 2, "idempotencyKey": "online-1"}, quote)
        self.assertEqual(order["fillPrice"], 2500.0)
        self.assertEqual(self.app.storage.market_account()["cash"], 245000.0)
        self.assertEqual(self.app.storage.market_orders()[0]["provider"], "UPSTOX")


if __name__ == "__main__":
    unittest.main()
