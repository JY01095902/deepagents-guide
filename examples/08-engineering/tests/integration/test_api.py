import json
import unittest
from importlib.util import find_spec

if find_spec("fastapi"):
    from fastapi.testclient import TestClient
    from travel_app.api import create_app


@unittest.skipUnless(find_spec("fastapi"), "8.7 需要 FastAPI")
class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(create_app()))

    def chat(self, message, thread="hotel"):
        return self.client.post("/chat", json={"thread_id": thread, "message": message})

    def stream(self, message):
        result = self.client.post("/chat/stream", json={"thread_id": "hotel", "message": message})
        self.assertTrue(result.headers["content-type"].startswith("text/event-stream"))
        for frame in result.text.strip().split("\n\n"):
            name, data = frame.splitlines()
            yield name.removeprefix("event: "), json.loads(data.removeprefix("data: "))

    def test_chat(self):
        self.assertIn("超出 60 元", self.chat("杭州房费460元").json()["answer"])
        self.assertEqual(self.chat("", "bad thread").status_code, 422)

    def test_stream(self):
        events = list(self.stream("杭州房费460元"))
        self.assertEqual(events[0][0], "start")
        self.assertEqual(events[-1][0], "done")
        chunks = [data["text"] for name, data in events if name == "delta"]
        self.assertGreater(len(chunks), 1)
        self.assertEqual("".join(chunks), events[-1][1]["answer"])

    def test_approve_only_once(self):
        pending = self.chat("预订杭州酒店一晚").json()
        self.assertEqual(pending["status"], "approval_required")
        self.assertEqual(self.chat("你好").status_code, 409)
        body = dict(thread_id="hotel", interrupt_id=pending["interrupt_id"], decision="approve")
        for bad in [dict(body, thread_id="other"), dict(body, interrupt_id="old")]:
            self.assertEqual(self.client.post("/resume", json=bad).status_code, 409)
        result = self.client.post("/resume", json=body).json()
        self.assertIn("模拟预订成功", result["answer"])
        self.assertEqual(self.client.post("/resume", json=body).status_code, 409)

    def test_stream_then_reject(self):
        name, pending = list(self.stream("预订杭州酒店一晚"))[-1]
        self.assertEqual(name, "approval")
        body = dict(thread_id="hotel", interrupt_id=pending["interrupt_id"], decision="reject")
        result = self.client.post("/resume", json=body).json()
        self.assertIn("未提交订单", result["answer"])
