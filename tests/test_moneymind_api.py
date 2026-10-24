import unittest
from unittest.mock import patch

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

    def test_universe_endpoint_pages_public_nse_bse_instruments(self):
        rows = [
            {"symbol": "AAA", "name": "Alpha", "exchange": "NSE", "exchanges": ["NSE"], "isin": "INE1", "instrumentKey": "NSE_EQ|INE1", "instrumentType": "EQ"},
            {"symbol": "BBB", "name": "Beta", "exchange": "BSE", "exchanges": ["BSE"], "isin": "INE2", "instrumentKey": "BSE_EQ|INE2", "instrumentType": "B"},
        ]
        with patch("backend.main.load_universe", return_value=rows):
            response = self.client.get("/api/moneymind/universe?page=2&page_size=1", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["total"], 2)
        self.assertEqual(payload["page"], 2)
        self.assertEqual(payload["rows"][0]["symbol"], "BBB")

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
