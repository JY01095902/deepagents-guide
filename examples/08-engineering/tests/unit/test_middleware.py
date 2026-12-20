import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from langchain_core.messages import ToolMessage

from travel_app.observability import LoggingMiddleware, RequestContext, logger


class MiddlewareTests(unittest.TestCase):
    def setUp(self):
        self.middleware = LoggingMiddleware()
        self.request = SimpleNamespace(
            runtime=SimpleNamespace(context=RequestContext("req-85")),
            tool_call={"name": "check_hotel", "id": "call-1"},
        )

    def test_passes_through_once(self):
        reply = ToolMessage(content="超出 60 元", tool_call_id="call-1")
        handler = Mock(return_value=reply)
        with self.assertLogs(logger, level="INFO") as logs:
            result = self.middleware.wrap_tool_call(self.request, handler)
        handler.assert_called_once_with(self.request)
        self.assertIs(result, reply)
        self.assertEqual([r.msg for r in logs.records], ["tool.start", "tool.end"])
        self.assertEqual(logs.records[-1].fields["request_id"], "req-85")

    def test_timeout_is_logged_and_propagated(self):
        failure = TimeoutError("测试超时")
        handler = Mock(side_effect=failure)
        with self.assertLogs(logger, level="ERROR") as logs:
            with self.assertRaises(TimeoutError) as caught:
                self.middleware.wrap_tool_call(self.request, handler)
        self.assertIs(caught.exception, failure)
        self.assertEqual(logs.records[-1].msg, "tool.error")
        self.assertEqual(logs.records[-1].fields["error_type"], "TimeoutError")
