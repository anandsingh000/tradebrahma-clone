import asyncio
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from backend.upstox_analytics import UPSTOX_USER_AGENT, UpstoxAnalyticsData


SEEN_HEADERS = {}


class _Response:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, _limit):
        return self.payload


def _fake_urlopen(request, timeout=15):
    del timeout
    SEEN_HEADERS["user_agent"] = request.get_header("User-agent")
    parsed = urlparse(request.full_url)
    query = parse_qs(parsed.query)
    if parsed.path.endswith("/instruments/search"):
        symbol = query.get("query", [""])[0].upper()
        if symbol == "RELIANCE":
            return _Response({"data": [{"instrument_key": "NSE_EQ|INE002A01018", "trading_symbol": "RELIANCE", "segment": "NSE_EQ"}]})
        return _Response({"data": []})
    if parsed.path.endswith("/market-quote/quotes"):
        return _Response({"data": {
            "NSE_EQ:RELIANCE": {
                "instrument_token": "NSE_EQ|INE002A01018",
                "symbol": "RELIANCE",
                "last_price": 2_900.0,
                "net_change": 29.0,
                "prev_close_price": 2_871.0,
                "volume": 1_000_000,
            },
            "NSE_INDEX:NIFTY50": {
                "instrument_token": "NSE_INDEX|Nifty 50",
                "symbol": "NIFTY 50",
                "last_price": 23_000.0,
                "net_change": 100.0,
                "prev_close_price": 22_900.0,
            },
        }})
    raise AssertionError(request.full_url)


class UpstoxAnalyticsTests(unittest.TestCase):
    def test_token_is_not_returned_and_quotes_are_normalised(self):
        SEEN_HEADERS.clear()
        client = UpstoxAnalyticsData()
        state = client.configure("secret-token")
        self.assertNotIn("secret-token", json.dumps(state))
        with patch("backend.upstox_analytics.urlopen", side_effect=_fake_urlopen):
            result = asyncio.run(client.refresh(["RELIANCE"], ["NIFTY 50"]))
        self.assertEqual(result["stocks"]["RELIANCE"]["ltp"], 2900.0)
        self.assertAlmostEqual(result["stocks"]["RELIANCE"]["changePercent"], 1.0099, places=3)
        self.assertEqual(result["tickers"]["NIFTY 50"]["ltp"], 23000.0)
        self.assertEqual(client.public_state()["status"], "CONNECTED")
        self.assertEqual(client.public_state()["quoteCount"], 2)
        self.assertEqual(SEEN_HEADERS["user_agent"], UPSTOX_USER_AGENT)

    def test_missing_token_returns_empty_snapshot(self):
        result = asyncio.run(UpstoxAnalyticsData().refresh(["RELIANCE"], []))
        self.assertEqual(result["stocks"], {})
        self.assertEqual(result["tickers"], {})


if __name__ == "__main__":
    unittest.main()
