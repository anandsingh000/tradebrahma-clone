import unittest
from datetime import datetime, timezone, timedelta

from backend.market_core import (ClassifiedTrade, Tick, TradeSide, aggregate_trades,
                                  candle_from_trades, classify_trade, depth_imbalance)


class MarketCoreTests(unittest.TestCase):
    def trade(self, price, qty, side):
        return ClassifiedTrade(datetime(2026, 10, 9, 9, 15, tzinfo=timezone.utc), price, qty, side, "FIXTURE", "fixture")

    def test_bid_ask_classification_is_explicitly_derived(self):
        tick = Tick(datetime(2026, 10, 9, tzinfo=timezone.utc), "NSE", "NIFTY", "1", 100, 99, 100, trade_quantity=5, source="fixture")
        result = classify_trade(tick)
        self.assertEqual(result.side, TradeSide.BUY)
        self.assertTrue(result.method.startswith("DERIVED"))

    def test_aggregation_and_candle(self):
        rows = [self.trade(100, 10, TradeSide.BUY), self.trade(99, 4, TradeSide.SELL)]
        self.assertEqual(aggregate_trades(rows)["delta"], 6)
        candle = candle_from_trades(rows)
        self.assertEqual((candle["open"], candle["high"], candle["low"], candle["close"]), (100, 100, 99, 99))
        self.assertEqual(candle["volume"], 14)

    def test_depth_imbalance(self):
        self.assertAlmostEqual(depth_imbalance(75, 25), 0.5)
        self.assertIsNone(depth_imbalance(0, 0))

    def test_naive_timestamp_and_invalid_values_are_rejected(self):
        with self.assertRaises(ValueError):
            classify_trade(Tick(datetime(2026, 10, 9), "NSE", "NIFTY", "1", 100))
        with self.assertRaises(ValueError):
            Tick(datetime.now(timezone.utc), "NSE", "NIFTY", "1", float("nan"))
        with self.assertRaises(ValueError):
            Tick(datetime.now(timezone.utc), "NSE", "NIFTY", "1", 100, bid_quantity=-1)

    def test_missing_quantity_does_not_create_print(self):
        tick = Tick(datetime.now(timezone.utc), "NSE", "NIFTY", "1", 100)
        self.assertIsNone(classify_trade(tick))

    def test_locked_quote_does_not_infer_side(self):
        tick = Tick(datetime.now(timezone.utc), "NSE", "NIFTY", "1", 100, 101, 99, trade_quantity=2)
        result = classify_trade(tick)
        self.assertEqual(result.side, TradeSide.UNKNOWN)

    def test_unknown_volume_is_retained_and_candles_are_sorted(self):
        later = self.trade(90, 3, TradeSide.UNKNOWN)
        earlier = ClassifiedTrade(later.timestamp - timedelta(minutes=1), 100, 5, TradeSide.BUY, "FIXTURE", "fixture")
        candle = candle_from_trades([later, earlier])
        self.assertEqual((candle["open"], candle["close"]), (100, 90))
        self.assertEqual(candle["total_quantity"], 8)
        self.assertEqual(candle["classified_quantity"], 5)


if __name__ == "__main__":
    unittest.main()
