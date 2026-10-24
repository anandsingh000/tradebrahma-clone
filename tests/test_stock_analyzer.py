import unittest

from backend.stock_analyzer import _build_strategies, _section_table, _statement_rows, _technical_analysis, _technical_from_scanner


def _bars(count=260):
    rows = []
    price = 100.0
    for index in range(count):
        price += 0.35 if index % 7 else -0.1
        rows.append({
            "date": f"2025-{(index % 12) + 1:02d}-{(index % 27) + 1:02d}",
            "open": price - 0.4,
            "high": price + 1.0,
            "low": price - 1.0,
            "close": price,
            "volume": 1000 + index * 4,
        })
    return rows


class StockAnalyzerTests(unittest.TestCase):
    def test_technical_analysis_exposes_reference_indicator_and_strategy_sections(self):
        result = _technical_analysis("TCS.NS", _bars(), _bars(), {"score": 75, "fundamentalScore": 80, "roe": 25, "revenueGrowth": 14, "pe": 24})
        labels = {item["label"] for item in result["indicators"]}
        self.assertEqual(result["status"], "VERIFIED")
        self.assertIn("RSI (14)", labels)
        self.assertIn("Bollinger Bands", labels)
        self.assertIn("Delivery %", labels)
        self.assertEqual(len(result["movingAverages"]), 8)
        self.assertEqual(len(result["strategies"]), 7)
        self.assertTrue(all("criteria" in strategy for strategy in result["strategies"]))

    def test_strategy_rules_keep_missing_inputs_explicit(self):
        strategies = _build_strategies({"price": 100, "rsi": None, "ema20": None, "ema50": None, "ema200": None, "sma200": None})
        self.assertEqual(len(strategies), 7)
        self.assertTrue(any(item["passed"] is None for item in strategies[0]["criteria"]))
        self.assertIn(strategies[0]["status"], {"UNAVAILABLE", "WAIT", "BEARISH"})

    def test_scanner_fallback_marks_candle_derived_values_unavailable(self):
        result = _technical_from_scanner({
            "symbol": "TCS",
            "price": 3500,
            "technicalScore": 75,
            "technicalRatingLabel": "Buy",
            "rsi": 61,
            "macd": 0.23,
            "macdSignal": 0.14,
            "adx": 30,
            "relativeVolume": 1.7,
            "sma20": 3400,
            "sma50": 3200,
            "sma200": 2800,
            "ema20": 3450,
            "ema50": 3250,
            "ema200": 2900,
            "position52w": 80,
            "score": 78,
            "fundamentalScore": 82,
            "roe": 30,
            "revenueGrowth": 12,
            "pe": 24,
        }, "rate limited")
        self.assertEqual(result["status"], "PARTIAL")
        self.assertEqual(len(result["indicators"]), 16)
        bollinger = next(item for item in result["indicators"] if item["key"] == "bollinger")
        self.assertEqual(bollinger["display"], "N/A")
        self.assertEqual(result["overallScore"], 75)

    def test_public_statement_table_parser_maps_annual_rows(self):
        page = """
        <section id="profit-loss"><table><tr><th></th><th>Mar 2025</th><th>Mar 2026</th><th>TTM</th></tr>
        <tr><td>Sales +</td><td>100</td><td>120</td><td>130</td></tr>
        <tr><td>Operating Profit</td><td>20</td><td>25</td><td>26</td></tr>
        <tr><td>Depreciation</td><td>4</td><td>5</td><td>5</td></tr>
        <tr><td>Net Profit +</td><td>10</td><td>12</td><td>13</td></tr>
        <tr><td>EPS in Rs</td><td>5</td><td>6</td><td>6.5</td></tr></table></section>
        """
        table = _section_table(page, "profit-loss")
        rows = _statement_rows(table, count=3)
        self.assertEqual([row["period"] for row in rows], ["Mar 2025", "Mar 2026", "TTM"])
        self.assertEqual(rows[1]["revenue"], 120)
        self.assertEqual(rows[1]["ebit"], 20)
        self.assertEqual(rows[1]["netProfit"], 12)


if __name__ == "__main__":
    unittest.main()
