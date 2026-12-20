import unittest
from unittest.mock import Mock

from langsmith import tracing_context
from pydantic import ValidationError

from travel_app.domain import HotelPolicy
from travel_app.tools import make_hotel_tool


class HotelToolTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(tracing_context(enabled=False))
        self.lookup = Mock(return_value=HotelPolicy(400, "测试制度"))
        self.tool = make_hotel_tool(self.lookup)

    def test_over_limit(self):
        result = self.tool.invoke({"city": "杭州", "amount": 460})
        self.lookup.assert_called_once_with("杭州")
        self.assertIn("超出 60 元", result)

    def test_no_policy(self):
        self.lookup.return_value = None
        result = self.tool.invoke({"city": "北京", "amount": 460})
        self.assertIn("无法核算", result)

    def test_missing_amount_never_queries_policy(self):
        with self.assertRaises(ValidationError):
            self.tool.invoke({"city": "杭州"})
        self.lookup.assert_not_called()
