import unittest

from backend.instrument_universe import build_all_instruments, build_universe, filter_instruments, filter_universe


class InstrumentUniverseTests(unittest.TestCase):
    def test_merges_cross_listed_isins_and_prefers_nse_quote_identity(self):
        rows = build_universe(
            [
                {
                    "segment": "NSE_EQ",
                    "instrument_type": "EQ",
                    "trading_symbol": "ACME",
                    "name": "Acme NSE",
                    "isin": "INE000000001",
                    "instrument_key": "NSE_EQ|INE000000001",
                }
            ],
            [
                {
                    "segment": "BSE_EQ",
                    "instrument_type": "A",
                    "trading_symbol": "ACME",
                    "name": "Acme BSE",
                    "isin": "INE000000001",
                    "instrument_key": "BSE_EQ|INE000000001",
                },
                {
                    "segment": "BSE_EQ",
                    "instrument_type": "B",
                    "trading_symbol": "BONLY",
                    "name": "B Only",
                    "isin": "INE000000002",
                    "instrument_key": "BSE_EQ|INE000000002",
                },
            ],
        )
        self.assertEqual(len(rows), 2)
        acme = next(row for row in rows if row["symbol"] == "ACME")
        self.assertEqual(acme["exchange"], "NSE")
        self.assertEqual(acme["exchanges"], ["BSE", "NSE"])
        self.assertEqual(acme["instrumentKey"], "NSE_EQ|INE000000001")

    def test_filters_by_exchange_and_company_query(self):
        rows = [
            {"symbol": "AAA", "name": "Alpha Finance", "isin": "1", "exchanges": ["NSE"]},
            {"symbol": "BBB", "name": "Beta Industries", "isin": "2", "exchanges": ["BSE"]},
        ]
        self.assertEqual([row["symbol"] for row in filter_universe(rows, "alpha")], ["AAA"])
        self.assertEqual([row["symbol"] for row in filter_universe(rows, exchange="BSE")], ["BBB"])

    def test_excludes_mutual_fund_isins_from_stock_universe(self):
        rows = build_universe(
            [],
            [{
                "segment": "BSE_EQ",
                "instrument_type": "B",
                "trading_symbol": "FUND1",
                "name": "Listed Fund",
                "isin": "INF000000001",
                "instrument_key": "BSE_EQ|INF000000001",
            }],
        )
        self.assertEqual(rows, [])

    def test_all_instruments_preserves_derivative_metadata_and_does_not_merge(self):
        rows = build_all_instruments(
            [
                {
                    "segment": "NSE_FO",
                    "exchange": "NSE",
                    "instrument_type": "CE",
                    "trading_symbol": "NIFTY 25000 CE 30 OCT 26",
                    "name": "NIFTY",
                    "instrument_key": "NSE_FO|1",
                    "underlying_symbol": "NIFTY",
                    "expiry": 1793384999000,
                    "strike_price": 25000,
                    "lot_size": 75,
                    "tick_size": 5,
                    "weekly": True,
                },
                {
                    "segment": "BSE_EQ",
                    "exchange": "BSE",
                    "instrument_type": "B",
                    "trading_symbol": "ACME",
                    "name": "Acme Limited",
                    "isin": "INE000000001",
                    "instrument_key": "BSE_EQ|INE000000001",
                },
            ],
            [
                {
                    "segment": "NSE_EQ",
                    "exchange": "NSE",
                    "instrument_type": "EQ",
                    "trading_symbol": "ACME",
                    "name": "Acme Limited",
                    "isin": "INE000000001",
                    "instrument_key": "NSE_EQ|INE000000001",
                }
            ],
        )
        self.assertEqual(len(rows), 3)
        option = next(row for row in rows if row["instrumentKey"] == "NSE_FO|1")
        self.assertEqual(option["instrumentClass"], "derivative")
        self.assertEqual(option["instrumentType"], "CE")
        self.assertEqual(option["strikePrice"], 25000)
        self.assertEqual(option["lotSize"], 75)
        self.assertTrue(option["weekly"])
        self.assertEqual({row["instrumentKey"] for row in filter_instruments(rows, instrument_class_filter="equity")}, {"BSE_EQ|INE000000001", "NSE_EQ|INE000000001"})


if __name__ == "__main__":
    unittest.main()
