import io
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from langchain_core.messages import ToolMessage

from travel_app.agent import build_agent
from travel_app.models import offline_model
from travel_app.observability import LoggingMiddleware, RequestContext, configure_logging, logger
from travel_app.policies import lookup
from travel_app.service import ask


class LoggingTests(unittest.TestCase):
    def setUp(self):
        self.output = io.StringIO()
        self.addCleanup(setattr, logger, "handlers", logger.handlers.copy())
        self.addCleanup(logger.setLevel, logger.level)
        configure_logging(self.output)

    def events(self):
        return [json.loads(line) for line in self.output.getvalue().splitlines()]

    def test_concurrent_requests(self):
        agent = build_agent(offline_model("杭州", 460), lookup)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda q: ask(agent, q), ["私密问题一", "私密问题二"]))
        self.assertTrue(all("60 元" in answer for answer in results))
        events = self.events()
        ids = {e["request_id"] for e in events}
        self.assertEqual(len(ids), 2)
        for rid in ids:
            self.assertTrue(rid)
            group = [e for e in events if e["request_id"] == rid]
            self.assertEqual([e["event"] for e in group], [
                "request.start", "model.start", "model.end", "tool.start",
                "tool.end", "model.start", "model.end", "request.end"])
            self.assertEqual([e["tool_calls"] for e in group if e["event"] == "model.end"], [1, 0])
            self.assertEqual(group[4]["tool"], "check_hotel")
            self.assertGreaterEqual(group[4]["duration_ms"], 0)
        self.assertNotIn("私密", self.output.getvalue())
        self.assertTrue(all("args" not in e for e in events))

    def test_failure_preserves_exception(self):
        def fail(city):
            raise RuntimeError("敏感异常详情")

        with self.assertRaises(RuntimeError):
            ask(build_agent(offline_model("杭州", 460), fail), "核对房费")
        self.assertEqual([e["event"] for e in self.events() if e["level"] == "ERROR"],
                         ["tool.error", "request.error"])
        self.assertNotIn("敏感异常详情", self.output.getvalue())

    def test_tool_error_message(self):
        request = SimpleNamespace(runtime=SimpleNamespace(context=RequestContext()),
                                  tool_call={"name": "test", "id": "t1"})
        failed = ToolMessage(content="拒绝", tool_call_id="t1", status="error")
        result = LoggingMiddleware().wrap_tool_call(request, lambda _: failed)
        self.assertIs(result, failed)
        self.assertEqual(self.events()[-1]["event"], "tool.error")

    def test_usage_metadata(self):
        request = SimpleNamespace(runtime=SimpleNamespace(context=RequestContext()), model=object())
        message = SimpleNamespace(usage_metadata={"input_tokens": 20, "output_tokens": 5,
                                                  "total_tokens": 25}, tool_calls=[])
        response = SimpleNamespace(result=[message])
        LoggingMiddleware().wrap_model_call(request, lambda _: response)
        self.assertEqual(self.events()[-1]["total_tokens"], 25)
