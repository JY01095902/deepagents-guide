import unittest
from unittest.mock import Mock, patch

from travel_app.agent import build_agent
from travel_app.observability import LoggingMiddleware, RequestContext
from travel_app.service import ask


class AgentTests(unittest.TestCase):
    @patch("travel_app.agent.create_deep_agent")
    def test_build_registers_hotel_tool(self, create):
        model = Mock()
        agent = build_agent(model, Mock())
        create.assert_called_once()
        config = create.call_args.kwargs
        self.assertIs(config["model"], model)
        self.assertEqual([t.name for t in config["tools"]], ["check_hotel"])
        self.assertIsInstance(config["middleware"][0], LoggingMiddleware)
        self.assertIs(config["context_schema"], RequestContext)
        self.assertIs(agent, create.return_value)

    def test_blank_question_skips_agent(self):
        agent = Mock()
        with self.assertRaises(ValueError):
            ask(agent, "  ")
        agent.invoke.assert_not_called()
