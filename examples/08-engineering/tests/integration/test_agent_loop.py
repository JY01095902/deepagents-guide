import unittest
from unittest.mock import Mock

from langchain_core.messages import AIMessage
from langsmith import tracing_context

from travel_app.agent import build_agent
from travel_app.models import DemoModel, offline_model
from travel_app.observability import RequestContext, logger
from travel_app.policies import lookup


class AgentLoopTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(tracing_context(enabled=False))
        self.lookup = Mock(wraps=lookup)

    def run_question(self, model, question):
        agent = build_agent(model, self.lookup)
        result = agent.invoke({"messages": [("user", question)]}, context=RequestContext())
        return result["messages"]

    def test_tool_call_and_return(self):
        with self.assertLogs(logger, level="INFO") as logs:
            messages = self.run_question(offline_model("杭州", 460), "杭州房费 460 元，超多少？")
        self.assertEqual([m.type for m in messages], ["human", "ai", "tool", "ai"])
        call = messages[1].tool_calls[0]
        self.assertEqual(call["name"], "check_hotel")
        self.assertEqual(call["args"], {"city": "杭州", "amount": 460})
        self.lookup.assert_called_once_with("杭州")
        self.assertEqual(messages[2].tool_call_id, call["id"])
        self.assertEqual(messages[2].status, "success")
        self.assertIn("超出 60 元", messages[2].text)
        self.assertEqual(messages[3].text, messages[2].text)
        self.assertEqual([r.msg for r in logs.records], [
            "model.start", "model.end", "tool.start", "tool.end", "model.start", "model.end"
        ])

    def test_direct_answer_skips_tool(self):
        model = DemoModel(responses=[AIMessage(content="你好！")])
        messages = self.run_question(model, "你好")
        self.assertEqual([m.type for m in messages], ["human", "ai"])
        self.lookup.assert_not_called()
