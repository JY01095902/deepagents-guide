import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from travel_app.agent import build_agent
from travel_app.config import SmithConfig
from travel_app.models import offline_model
from travel_app.policies import lookup
from travel_app.service import ask


class TracingTests(unittest.TestCase):
    def setUp(self):
        self.agent = build_agent(offline_model("杭州", 460), lookup)

    def test_local_tree(self):
        with patch("travel_app.tracing.Client") as client, redirect_stdout(io.StringIO()) as out:
            ask(self.agent, "核对住宿费用", trace="local")
        client.assert_not_called()
        tree = out.getvalue()
        self.assertEqual(tree.count("[Trace ID]"), 1)
        self.assertEqual(tree.count("DemoModel [llm]"), 2)
        self.assertIn("check_hotel [tool]", tree)
        self.assertIn("模型未返回用量", tree)
        request, trace = tree.splitlines()[:2]
        self.assertEqual(request.split()[-1], trace.split()[-1].replace("-", ""))

    def test_smith_with_mock_client(self):
        with patch("travel_app.tracing.Client") as factory, redirect_stdout(io.StringIO()):
            client = factory.return_value
            ask(self.agent, "核对住宿费用", trace="smith", settings=SmithConfig("test-only"))
            client.flush.assert_called_once()
            client.close.assert_called_once()
            calls = [c.kwargs for c in client.create_run.call_args_list]
            root = next(c for c in calls if c.get("name") == "hotel-check")
            self.assertEqual(root["session_name"], "deepagents-demo")
            self.assertEqual(root["extra"]["metadata"]["request_id"], root["id"].hex)
            self.assertTrue(any(c["name"] == "check_hotel" for c in calls))
