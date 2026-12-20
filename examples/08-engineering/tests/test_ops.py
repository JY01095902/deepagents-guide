import os
import unittest
from unittest.mock import patch

try:
    from fastapi.testclient import TestClient
except ImportError:
    raise unittest.SkipTest("需要 FastAPI 和 httpx")

from travel_app.ops import create_ops_app


@patch.dict(os.environ, TRIP_ALICE_TOKEN="demo-a", TRIP_BOB_TOKEN="demo-b", TRIP_CONCURRENCY="2")
class OpsTest(unittest.TestCase):
    def test_drain(self):
        with patch("travel_app.ops.Path") as path, TestClient(create_ops_app()) as client:
            marker = path.return_value
            marker.exists.return_value = True
            self.assertEqual(client.get("/livez").status_code, 200)
            self.assertEqual(client.get("/readyz").status_code, 503)
            self.assertIn("trip_ready 0", client.get("/metrics").text)
            for route in ("/chat", "/chat/stream", "/resume"):
                self.assertEqual(client.post(route).status_code, 503)
            marker.exists.return_value = False
            self.assertEqual(client.get("/readyz").status_code, 200)
            response = client.post("/chat", headers={"Authorization": "Bearer demo-a"},
                                   json={"thread_id": "demo", "message": "杭州房费460元"})
            self.assertEqual(response.json()["status"], "completed")
            metrics = client.get("/metrics").text
            for line in ("trip_ready 1", "trip_requests_total 1", "trip_rejected_total 3",
                         "trip_errors_total 0"):
                self.assertIn(line, metrics)

    def test_invalid_limit(self):
        with patch.dict(os.environ, TRIP_CONCURRENCY="0"), self.assertRaises(ValueError):
            create_ops_app()
