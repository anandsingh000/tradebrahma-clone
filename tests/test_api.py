import unittest
from fastapi.testclient import TestClient

from backend.main import app


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_state_and_capabilities_expose_paper_lab(self):
        response = self.client.get("/api/state", headers={"host": "127.0.0.1:8797"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "PAPER_READY")
        self.assertEqual(response.json()["mode"], "PAPER_LAB")
        self.assertEqual(self.client.get("/api/capabilities", headers={"host": "127.0.0.1:8797"}).status_code, 200)
        self.assertEqual(self.client.get("/api/tools", headers={"host": "127.0.0.1:8797"}).status_code, 200)

    def test_health_check_does_not_require_upstream_access(self):
        response = self.client.get("/healthz", headers={"host": "127.0.0.1:8797"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "service": "sab-ka-saath-sab-ka-vikas"})

    def test_mutations_require_local_write_capability(self):
        payload = {"sourceName": "blocked.csv", "content": "strike,ce_oi,pe_oi\n25000,1,2\n"}
        blocked = self.client.post("/api/snapshots/import", headers={"host": "127.0.0.1:8797"}, json=payload)
        self.assertEqual(blocked.status_code, 403)
        allowed = self.client.post("/api/snapshots/import", headers={"host": "127.0.0.1:8797", "x-lab-write-token": "local-paper-lab-v1"}, json=payload)
        self.assertEqual(allowed.status_code, 200)

    def test_online_state_is_public_without_credentials(self):
        response = self.client.get("/api/online/state", headers={"host": "127.0.0.1:8797"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "NOT_CONNECTED")
        self.assertNotIn("access_token", response.text)
        self.assertNotIn("api_key", response.text)

    def test_host_and_static_traversal(self):
        self.assertEqual(self.client.get("/", headers={"host": "127.0.0.1:8797"}).status_code, 200)
        self.assertEqual(self.client.get("/frontend/../README.md", headers={"host": "127.0.0.1:8797"}).status_code, 404)
        self.assertEqual(self.client.get("/api/state", headers={"host": "evil.example"}).status_code, 400)

    def test_websocket_is_status_only_and_origin_checked(self):
        with self.client.websocket_connect("/ws/state", headers={"host": "127.0.0.1:8797", "origin": "http://127.0.0.1:8797"}) as socket:
            message = socket.receive_json()
            self.assertEqual(message["type"], "status")
            self.assertEqual(message["state"]["status"], "PAPER_READY")
        with self.assertRaises(Exception):
            with self.client.websocket_connect("/ws/state", headers={"host": "127.0.0.1:8797", "origin": "https://evil.example"}):
                pass
