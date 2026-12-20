import unittest

from travel_app.agent import build_agent
from travel_app.domain import HotelPolicy, excess
from travel_app.models import offline_model
from travel_app.policies import lookup
from travel_app.service import ask


class HotelTests(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(excess(460, 400), 60)
        self.assertEqual(excess(400, 400), 0)
        self.assertEqual(excess(350, 400), 0)
        with self.assertRaises(ValueError):
            excess(-1, 400)

    def test_replace_policy(self):
        def updated(city):
            return HotelPolicy(450, "测试制度") if city == "杭州" else None

        for source, expected in [(lookup, "超出 60 元"), (updated, "超出 10 元")]:
            agent = build_agent(offline_model("杭州", 460), source)
            self.assertIn(expected, ask(agent, "杭州一晚 460 元，超出多少？"))

    def test_unknown_city(self):
        agent = build_agent(offline_model("北京", 460), lookup)
        self.assertIn("无法核算", ask(agent, "北京一晚 460 元，超出多少？"))
