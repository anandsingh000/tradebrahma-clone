import json
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import main
from backend.tradebrahma_adapter import (
    DEFAULT_UPSTREAM_BASE,
    TradeBrahmaAdapter,
    TradeBrahmaConfigurationError,
    TradeBrahmaUpstreamError,
    normalize_upstream_base,
)


class FakeResponse:
    def __init__(self, payload, status_code=200, content_length=None):
        self.status_code = status_code
        self.content = json.dumps(payload).encode("utf-8")
        self.headers = {"content-length": str(content_length if content_length is not None else len(self.content))}

    def json(self):
        return json.loads(self.content)


class FakeClient:
    def __init__(self, response, calls, **kwargs):
        self.response = response
        self.calls = calls
        self.kwargs = kwargs

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False

    async def get(self, url, *, params, headers):
        self.calls.append({"url": url, "params": params, "headers": headers})
        return self.response


class TradeBrahmaAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_public_search_uses_fixed_path_bounded_params_and_no_auth_headers(self):
        calls = []
        response = FakeResponse({"success": True, "results": []})

        def factory(**kwargs):
            return FakeClient(response, calls, **kwargs)

        adapter = TradeBrahmaAdapter("https://Example.test/", client_factory=factory)
        payload = await adapter.search_ema_instruments("  RELIANCE  ", 7)

        self.assertEqual(payload, {"success": True, "results": []})
        self.assertEqual(calls[0]["url"], "https://example.test/api/ema-scanner-1210/search")
        self.assertEqual(calls[0]["params"], {"q": "RELIANCE", "limit": 7})
        self.assertEqual(calls[0]["headers"], {"Accept": "application/json"})

    async def test_upstream_status_is_not_reflected_as_a_body(self):
        calls = []
        response = FakeResponse({"error": "private upstream detail"}, status_code=500)
        adapter = TradeBrahmaAdapter(
            "http://example.test",
            client_factory=lambda **kwargs: FakeClient(response, calls, **kwargs),
        )

        with self.assertRaises(TradeBrahmaUpstreamError) as caught:
            await adapter.ema_scanner_options()
        self.assertEqual(caught.exception.status_code, 502)
        self.assertNotIn("private upstream detail", caught.exception.detail)

    def test_base_must_be_a_http_origin(self):
        self.assertEqual(normalize_upstream_base(), DEFAULT_UPSTREAM_BASE)
        self.assertEqual(normalize_upstream_base(" HTTPS://TradeBrahma.in/ "), DEFAULT_UPSTREAM_BASE)
        for value in (
            "ftp://tradebrahma.in",
            "file:///etc/passwd",
            "https://user:password@tradebrahma.in",
            "https://tradebrahma.in/api",
            "https://tradebrahma.in?next=private",
        ):
            with self.subTest(value=value):
                with self.assertRaises(TradeBrahmaConfigurationError):
                    normalize_upstream_base(value)

    def test_environment_base_is_normalized(self):
        with patch.dict(os.environ, {"TRADEBRAHMA_UPSTREAM_BASE": "http://localhost:9000/"}):
            self.assertEqual(normalize_upstream_base(), "http://localhost:9000")


class CloneRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)

    def test_clone_routes_proxy_only_public_resources(self):
        class FakeAdapter:
            def __init__(self):
                self.calls = []

            async def ema_scanner_options(self):
                self.calls.append(("options",))
                return {"success": True, "periodSets": []}

            async def search_ema_instruments(self, query, limit):
                self.calls.append(("search", query, limit))
                return {"success": True, "query": query, "results": []}

            async def public_messages(self, limit, offset):
                self.calls.append(("messages", limit, offset))
                return {"success": True, "messages": []}

        adapter = FakeAdapter()
        with patch.object(main, "tradebrahma", adapter):
            headers = {"host": "127.0.0.1:8797", "authorization": "Bearer should-not-forward"}
            self.assertEqual(self.client.get("/api/clone/ema/options", headers=headers).status_code, 200)
            search = self.client.get("/api/clone/ema/search?q=RELIANCE&limit=3", headers=headers)
            messages = self.client.get("/api/clone/messages?limit=2&offset=4", headers=headers)

        self.assertEqual(search.status_code, 200)
        self.assertEqual(messages.status_code, 200)
        self.assertEqual(
            adapter.calls,
            [("options",), ("search", "RELIANCE", 3), ("messages", 2, 4)],
        )

    def test_clone_search_bounds_query_and_returns_clear_upstream_error(self):
        too_long = self.client.get(
            "/api/clone/ema/search?q=" + ("x" * 65),
            headers={"host": "127.0.0.1:8797"},
        )
        self.assertEqual(too_long.status_code, 422)

        class ErrorAdapter:
            async def ema_scanner_options(self):
                raise TradeBrahmaUpstreamError("TradeBrahma request timed out.", status_code=504, code="upstream_timeout")

        with patch.object(main, "tradebrahma", ErrorAdapter()):
            response = self.client.get("/api/clone/ema/options", headers={"host": "127.0.0.1:8797"})
        self.assertEqual(response.status_code, 504)
        self.assertEqual(response.json(), {"detail": "TradeBrahma request timed out.", "source": "tradebrahma", "code": "upstream_timeout"})


if __name__ == "__main__":
    unittest.main()
