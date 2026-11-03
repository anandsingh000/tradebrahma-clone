import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend import main


class MoneyMindApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.headers = {"host": "127.0.0.1:8797"}

    def test_dashboard_returns_api_owned_market_and_stock_data(self):
        response = self.client.get("/api/moneymind/dashboard", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["market"]["dataSource"], "LOCAL_CLEAN_ROOM_DATASET")
        self.assertFalse(payload["market"]["isLive"])
        self.assertGreater(payload["universeCount"], 0)
        self.assertGreater(len(payload["stocks"]), 0)

    def test_screener_filters_are_applied_by_the_backend(self):
        response = self.client.get(
            "/api/moneymind/screener",
            params={"view": "long_term", "cap": "large"},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        rows = response.json()["rows"]
        self.assertTrue(rows)
        self.assertTrue(all(row["marketCap"] == "Large" for row in rows))
        self.assertTrue(all("long_term" in row["strategies"] and row["score"] >= 85 for row in rows))

    def test_search_and_unknown_view_have_explicit_results(self):
        search = self.client.get("/api/moneymind/search?q=RELIANCE", headers=self.headers)
        self.assertEqual(search.status_code, 200)
        self.assertEqual(search.json()["rows"][0]["symbol"], "RELIANCE")

        invalid = self.client.get("/api/moneymind/screener?view=not-a-view", headers=self.headers)
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("Unknown MoneyMind view", invalid.json()["detail"])

    def test_stock_detail_withholds_unverified_financial_statements(self):
        response = self.client.get("/api/moneymind/stocks/TCS", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        fundamentals = response.json()["stock"]["fundamentals"]
        self.assertEqual(fundamentals["status"], "UNAVAILABLE")
        self.assertEqual(fundamentals["metrics"], {})

    def test_research_screener_uses_broad_verified_rows(self):
        rows = [
            {
                "symbol": "TCS",
                "name": "Tata Consultancy Services",
                "sector": "Technology",
                "industry": "Software",
                "marketCap": "Large",
                "marketCapCr": 120000,
                "price": 3500,
                "change": 1.2,
                "relativeVolume": 1.1,
                "score": 82,
                "technicalRating": 0.5,
                "technicalRatingLabel": "Strong Buy",
                "technicalScore": 75,
                "fundamentalScore": 92,
                "signal": "STRONG BUY",
                "rsi": 61,
                "adx": 30,
                "pe": 25,
                "roe": 45,
                "revenueGrowth": 12,
                "earningsGrowth": 10,
                "trend": "Uptrend",
                "strategies": ["long_term", "quality"],
                "revenueCr": 1000,
                "netIncomeCr": 250,
                "freeCashFlowCr": 200,
                "valuationStatus": "NEUTRAL",
                "high52": 3600,
                "low52": 2800,
                "allTimeHigh": 4400,
                "allTimeLow": 120,
                "percentBelowAllTimeHigh": 20.5,
                "percentAboveAllTimeLow": 2816.7,
                "fundamentals": {"status": "VERIFIED", "metrics": {"revenue": 1000}, "unit": "INR crore"},
            },
            {
                "symbol": "INFY",
                "name": "Infosys",
                "sector": "Technology",
                "industry": "Software",
                "marketCap": "Large",
                "marketCapCr": 90000,
                "price": 1500,
                "change": -0.5,
                "relativeVolume": 0.8,
                "score": 60,
                "technicalRating": 0,
                "technicalRatingLabel": "Neutral",
                "technicalScore": 50,
                "fundamentalScore": 75,
                "signal": "NEUTRAL",
                "rsi": 48,
                "adx": 18,
                "pe": 22,
                "roe": 30,
                "revenueGrowth": 5,
                "earningsGrowth": 3,
                "trend": "Sideways",
                "strategies": ["quality"],
                "revenueCr": 900,
                "netIncomeCr": 200,
                "freeCashFlowCr": None,
                "high52": 1700,
                "low52": 1200,
                "fundamentals": {"status": "VERIFIED", "metrics": {"revenue": 900}, "unit": "INR crore"},
            },
        ]
        with patch("backend.main.load_research_universe", return_value=rows):
            response = self.client.get("/api/moneymind/research/screener?view=long_term", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["dataSource"], "TRADINGVIEW_PUBLIC_SCANNER")
        self.assertEqual(payload["universeCount"], 2)
        self.assertTrue(payload["rows"])
        self.assertEqual(payload["rows"][0]["fundamentals"]["status"], "VERIFIED")
        self.assertEqual(payload["rows"][0]["marketCapCr"], 120000)
        self.assertEqual(payload["rows"][0]["allTimeHigh"], 4400)
        self.assertEqual(payload["rows"][0]["allTimeLow"], 120)
        self.assertEqual(payload["rows"][0]["percentBelowAllTimeHigh"], 20.5)
        self.assertEqual(payload["rows"][0]["percentAboveAllTimeLow"], 2816.7)
        self.assertEqual(payload["rows"][0]["valuationStatus"], "NEUTRAL")

    def test_research_screener_falls_back_without_dashboard_503(self):
        with patch("backend.main.load_research_universe", return_value=[]), patch(
            "backend.main.research_feed_state",
            return_value={
                "status": "UNAVAILABLE",
                "lastError": "simulated provider outage",
                "message": "Research provider unavailable; showing the local clean-room snapshot.",
            },
        ):
            response = self.client.get("/api/moneymind/research/screener?view=sector_screener", headers=self.headers)

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["researchStatus"], "LOCAL_FALLBACK")
        self.assertEqual(payload["dataSource"], "LOCAL_CLEAN_ROOM_DATASET")
        self.assertTrue(payload["rows"])
        self.assertIn("local clean-room snapshot", payload["message"])

    def test_research_search_uses_live_instrument_directory_when_scanner_is_unavailable(self):
        directory_row = {
            "symbol": "INFY",
            "name": "INFOSYS LIMITED",
            "exchange": "NSE",
            "exchanges": ["NSE", "BSE"],
            "isin": "INE009A01021",
            "instrumentKey": "NSE_EQ|INE009A01021",
            "instrumentType": "EQ",
        }
        quoted_row = dict(directory_row, price=1550.0, change=1.25, isLive=True, liveVolume=1000000, quoteReceivedAt="now")
        state = {"status": "CONNECTED", "provider": "UPSTOX", "message": "Live"}
        with patch("backend.main.load_research_universe", return_value=[]), patch(
            "backend.main.search_universe", new=AsyncMock(return_value=[directory_row])
        ), patch(
            "backend.main.enrich_moneymind", new=AsyncMock(return_value=([quoted_row], None, state, None))
        ):
            response = self.client.get("/api/moneymind/research/search?q=INFY", headers=self.headers)

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["rows"][0]["symbol"], "INFY")
        self.assertEqual(payload["rows"][0]["price"], 1550.0)
        self.assertTrue(payload["rows"][0]["isLive"])
        self.assertEqual(payload["dataSource"], "UPSTOX_ANALYTICS_LIVE_QUOTES_PLUS_PUBLIC_INSTRUMENT_MASTER")

    def test_research_row_calculates_all_time_distance_percentages(self):
        from backend.research_engine import _row

        row = _row({
            "ticker": "NSE:TEST",
            "description": "Test Limited",
            "close": 75,
            "price_52_week_high": 100,
            "price_52_week_low": 50,
            "all_time_high": 120,
            "all_time_low": 10,
        })
        self.assertEqual(row["allTimeHigh"], 120)
        self.assertEqual(row["allTimeLow"], 10)
        self.assertEqual(row["percentBelowAllTimeHigh"], 37.5)
        self.assertEqual(row["percentAboveAllTimeLow"], 650.0)

    def test_research_row_classifies_valuation_from_pe_and_pb(self):
        from backend.research_engine import _row

        undervalued = _row({"ticker": "NSE:VALUE", "close": 10, "price_earnings_ttm": 12})
        neutral = _row({"ticker": "NSE:FAIR", "close": 10, "price_earnings_ttm": 25})
        overvalued = _row({"ticker": "NSE:HOT", "close": 10, "price_earnings_ttm": 45})
        pb_fallback = _row({"ticker": "NSE:BOOK", "close": 10, "price_book_fq": 1.2})
        unavailable = _row({"ticker": "NSE:NONE", "close": 10})
        self.assertEqual(undervalued["valuationStatus"], "UNDERVALUED")
        self.assertEqual(neutral["valuationStatus"], "NEUTRAL")
        self.assertEqual(overvalued["valuationStatus"], "OVERVALUED")
        self.assertEqual(pb_fallback["valuationStatus"], "UNDERVALUED")
        self.assertEqual(unavailable["valuationStatus"], "UNAVAILABLE")

    def test_research_stock_detail_includes_detailed_analyzer_sections(self):
        stock = {
            "symbol": "TCS",
            "name": "Tata Consultancy Services",
            "sector": "Technology",
            "industry": "Software",
            "marketCap": "Large",
            "score": 80,
            "signal": "BUY",
            "price": 3500,
            "change": 1.2,
            "pe": 25,
            "forwardPe": None,
            "eps": 140,
            "roe": 40,
            "revenueGrowth": 12,
            "earningsGrowth": 10,
            "rsi": 60,
            "adx": 30,
            "volume": 1.5,
            "trend": "Uptrend",
            "strategies": ["quality"],
            "stopLoss": None,
            "target": None,
            "high52": 3800,
            "low52": 2800,
            "fundamentals": {"status": "VERIFIED", "metrics": {"revenue": 1000}, "unit": "INR crore"},
        }
        analysis = {
            "symbol": "TCS",
            "technical": {"status": "VERIFIED", "indicators": [{"key": "rsi"}], "movingAverages": [], "strategies": [], "history": []},
            "financials": {"status": "VERIFIED", "annual": [{"period": "Mar 2026", "revenue": 1000}], "quarterly": [], "metrics": {}},
            "news": {"status": "VERIFIED", "items": []},
        }
        with patch("backend.main.load_research_universe", return_value=[stock]), patch("backend.main.find_research_stock", return_value=stock), patch("backend.main.load_stock_analysis", new=AsyncMock(return_value=analysis)):
            response = self.client.get("/api/moneymind/research/stocks/TCS", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["analysis"]["technical"]["status"], "VERIFIED")
        self.assertEqual(payload["analysis"]["financials"]["annual"][0]["revenue"], 1000)
        self.assertEqual(payload["analysis"]["news"]["items"], [])

    def test_research_agents_publish_scan_receipts(self):
        receipt = {
            "runId": "run-1",
            "status": "RUNNING",
            "universeCount": 5465,
            "updatedRows": 5465,
            "message": "Scanning",
            "agents": [{"id": "universe", "status": "QUEUED"}],
        }
        with patch("backend.main.research_agents_status", return_value=receipt), patch("backend.main.start_scan", new=AsyncMock(return_value=receipt)):
            status = self.client.get("/api/moneymind/agents/status", headers=self.headers)
            scan = self.client.post("/api/moneymind/agents/scan", headers=self.headers)
        self.assertEqual(status.status_code, 200)
        self.assertEqual(scan.status_code, 200)
        self.assertEqual(scan.json()["universeCount"], 5465)

    def test_fresh_stock_detail_runs_a_coordinated_scan_before_lookup(self):
        stock = {
            "symbol": "TCS",
            "name": "Tata Consultancy Services",
            "sector": "Technology",
            "industry": "Software",
            "marketCap": "Large",
            "score": 80,
            "signal": "BUY",
            "price": 3500,
            "change": 1.2,
            "pe": 25,
            "forwardPe": None,
            "eps": 140,
            "roe": 40,
            "revenueGrowth": 12,
            "earningsGrowth": 10,
            "rsi": 60,
            "adx": 30,
            "volume": 1.5,
            "trend": "Uptrend",
            "strategies": ["quality"],
            "stopLoss": None,
            "target": None,
            "high52": 3800,
            "low52": 2800,
            "fundamentals": {"status": "VERIFIED", "metrics": {}, "unit": "INR crore"},
        }
        analysis = {"symbol": "TCS", "technical": {"status": "PARTIAL", "indicators": [], "movingAverages": [], "strategies": [], "history": []}, "financials": {"status": "VERIFIED", "annual": [], "quarterly": [], "metrics": {}}, "news": {"status": "VERIFIED", "items": []}}
        with patch("backend.main.run_scan_now", new=AsyncMock(return_value={"status": "COMPLETED"})) as refresh, patch("backend.main.load_research_universe", return_value=[stock]), patch("backend.main.find_research_stock", return_value=stock), patch("backend.main.load_stock_analysis", new=AsyncMock(return_value=analysis)):
            response = self.client.get("/api/moneymind/research/stocks/TCS?fresh=true", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        refresh.assert_awaited_once_with(force=True)
        self.assertEqual(response.json()["analysis"]["technical"]["status"], "PARTIAL")

    def test_research_horizon_views_use_distinct_rules_and_ordering(self):
        rows = [
            {
                "symbol": "MOMENTUM",
                "name": "Momentum Co",
                "sector": "Technology",
                "industry": "Software",
                "marketCap": "Mid",
                "marketCapCr": 30000,
                "price": 120,
                "change": 3,
                "relativeVolume": 2.4,
                "score": 70,
                "technicalScore": 80,
                "fundamentalScore": None,
                "technicalRating": 0.7,
                "rsi": 60,
                "sma20": 118,
                "sma50": None,
                "sma200": None,
                "trend": "Sideways",
                "roe": None,
                "revenueGrowth": None,
                "earningsGrowth": None,
                "strategies": ["technical_buy"],
            },
            {
                "symbol": "SWING",
                "name": "Swing Co",
                "sector": "Technology",
                "industry": "Software",
                "marketCap": "Mid",
                "marketCapCr": 30000,
                "price": 220,
                "change": 1,
                "relativeVolume": 1.2,
                "score": 78,
                "technicalScore": 78,
                "fundamentalScore": 78,
                "technicalRating": 0.35,
                "rsi": 80,
                "sma20": 215,
                "sma50": 205,
                "sma200": 180,
                "trend": "Uptrend",
                "roe": 12,
                "revenueGrowth": 4,
                "earningsGrowth": 4,
                "strategies": ["long_term"],
            },
            {
                "symbol": "POSITION",
                "name": "Position Co",
                "sector": "Technology",
                "industry": "Software",
                "marketCap": "Large",
                "marketCapCr": 100000,
                "price": 320,
                "change": 0.2,
                "relativeVolume": 0.8,
                "score": 82,
                "technicalScore": 72,
                "fundamentalScore": 96,
                "technicalRating": 0.15,
                "rsi": 52,
                "sma20": 315,
                "sma50": 300,
                "sma200": 250,
                "trend": "Uptrend",
                "roe": 22,
                "revenueGrowth": 18,
                "earningsGrowth": 15,
                "strategies": ["long_term", "quality", "growth"],
            },
        ]
        for row in rows:
            row.update({"revenueCr": None, "netIncomeCr": None, "freeCashFlowCr": None})
        with patch("backend.main.load_research_universe", return_value=rows):
            ten = self.client.get("/api/moneymind/research/screener?view=period_10", headers=self.headers).json()
            twenty = self.client.get("/api/moneymind/research/screener?view=period_20", headers=self.headers).json()
            thirty = self.client.get("/api/moneymind/research/screener?view=period_30", headers=self.headers).json()
        self.assertEqual([row["symbol"] for row in ten["rows"]], ["MOMENTUM"])
        self.assertEqual([row["symbol"] for row in twenty["rows"]], ["POSITION", "SWING"])
        self.assertEqual([row["symbol"] for row in thirty["rows"]], ["POSITION"])

    def test_sector_and_most_traded_views_are_server_filtered(self):
        sector = self.client.get(
            "/api/moneymind/screener",
            params={"view": "sector_screener", "sector": "it"},
            headers=self.headers,
        )
        self.assertEqual(sector.status_code, 200)
        self.assertTrue(sector.json()["rows"])
        self.assertTrue(all(row["sector"] == "Technology" for row in sector.json()["rows"]))

        traded = self.client.get("/api/moneymind/screener?view=most_traded", headers=self.headers)
        self.assertEqual(traded.status_code, 200)
        rows = traded.json()["rows"]
        self.assertEqual(rows, sorted(rows, key=lambda row: row["volume"], reverse=True))

    def test_upstox_state_never_returns_the_session_token(self):
        main.upstox_analytics.configure("session-secret")
        try:
            response = self.client.get("/api/moneymind/upstox/state", headers=self.headers)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("session-secret", response.text)
            self.assertEqual(response.json()["mode"], "ANALYTICS_TOKEN_READ_ONLY")
        finally:
            main.upstox_analytics.disconnect()

    def test_upstox_runtime_token_submission_is_disabled(self):
        main.upstox_analytics.disconnect()
        response = self.client.post(
            "/api/moneymind/upstox/connect",
            headers=self.headers,
            json={"access_token": "browser-secret-must-not-be-accepted"},
        )
        self.assertEqual(response.status_code, 410)
        self.assertNotIn("browser-secret-must-not-be-accepted", response.text)
        self.assertIn("server-managed", response.json()["detail"])

    def test_universe_endpoint_pages_public_nse_bse_instruments(self):
        rows = [
            {"symbol": "AAA", "name": "Alpha", "exchange": "NSE", "exchanges": ["NSE"], "isin": "INE1", "instrumentKey": "NSE_EQ|INE1", "instrumentType": "EQ"},
            {"symbol": "BBB", "name": "Beta", "exchange": "BSE", "exchanges": ["BSE"], "isin": "INE2", "instrumentKey": "BSE_EQ|INE2", "instrumentType": "B"},
        ]
        with patch("backend.main.load_universe", return_value=rows), patch("backend.main.load_research_universe", return_value=[]):
            response = self.client.get("/api/moneymind/universe?page=2&page_size=1", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["total"], 2)
        self.assertEqual(payload["page"], 2)
        self.assertEqual(payload["rows"][0]["symbol"], "BBB")

    def test_universe_rows_receive_matching_research_range_fields(self):
        rows = [
            {"symbol": "AAA", "name": "Alpha", "exchange": "NSE", "exchanges": ["NSE"], "isin": "INE1", "instrumentKey": "NSE_EQ|INE1", "instrumentType": "EQ"},
        ]
        research = [
            {"symbol": "AAA", "price": 90, "high52": 110, "low52": 60, "allTimeHigh": 150, "allTimeLow": 20},
        ]
        with patch("backend.main.load_universe", return_value=rows), patch("backend.main.load_research_universe", return_value=research):
            response = self.client.get("/api/moneymind/universe?page_size=1", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        item = response.json()["rows"][0]
        self.assertEqual(item["researchPrice"], 90)
        self.assertEqual(item["high52"], 110)
        self.assertEqual(item["low52"], 60)
        self.assertEqual(item["allTimeHigh"], 150)
        self.assertEqual(item["allTimeLow"], 20)

    def test_all_instruments_endpoint_filters_without_merging_contracts(self):
        rows = [
            {
                "symbol": "NIFTY 25000 CE 30 OCT 26",
                "name": "NIFTY",
                "exchange": "NSE",
                "exchanges": ["NSE"],
                "isin": None,
                "instrumentKey": "NSE_FO|1",
                "instrumentType": "CE",
                "instrumentClass": "derivative",
                "segment": "NSE_FO",
                "strikePrice": 25000,
                "lotSize": 75,
                "expiryDate": "2026-10-30",
            },
            {
                "symbol": "ACME",
                "name": "Acme Limited",
                "exchange": "BSE",
                "exchanges": ["BSE"],
                "isin": "INE1",
                "instrumentKey": "BSE_EQ|INE1",
                "instrumentType": "B",
                "instrumentClass": "equity",
                "segment": "BSE_EQ",
            },
        ]
        with patch("backend.main.load_all_instruments", return_value=rows), patch("backend.main.load_research_universe", return_value=[]):
            response = self.client.get("/api/moneymind/instruments?category=derivative&page_size=1", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["catalogCount"], 2)
        self.assertEqual(payload["total"], 1)
        self.assertEqual(payload["rows"][0]["instrumentKey"], "NSE_FO|1")
        self.assertEqual(payload["rows"][0]["lotSize"], 75)
        with patch("backend.main.load_all_instruments", return_value=rows), patch("backend.main.load_research_universe", return_value=[]):
            unfiltered = self.client.get("/api/moneymind/instruments?page_size=2", headers=self.headers)
        self.assertEqual(unfiltered.status_code, 200)
        self.assertEqual(unfiltered.json()["total"], 2)

    def test_server_environment_token_is_auto_configured_without_being_returned(self):
        original = dict(main.LOCAL_ENV)
        main.upstox_analytics.disconnect()
        main.LOCAL_ENV["UPSTOX_ANALYTICS_TOKEN"] = "server-secret"
        try:
            response = self.client.get("/api/moneymind/upstox/state", headers=self.headers)
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["provider"], "UPSTOX")
            self.assertEqual(payload["mode"], "ANALYTICS_TOKEN_READ_ONLY")
            self.assertNotIn("server-secret", response.text)
        finally:
            main.LOCAL_ENV.clear()
            main.LOCAL_ENV.update(original)
            main.upstox_analytics.disconnect()


if __name__ == "__main__":
    unittest.main()
