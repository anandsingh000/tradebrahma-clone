import unittest

from backend.instrument_universe import build_universe, filter_universe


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


if __name__ == "__main__":
    unittest.main()
