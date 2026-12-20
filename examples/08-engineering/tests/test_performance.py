import unittest
from decimal import Decimal

from langsmith import tracing_context

from optimize import COMPARE, FAQ, ask, build
from travel_app.performance import Meter, RateLimited


class PerformanceTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(tracing_context(enabled=False))
        self.now = 0

    def test_cache_scope_and_expiry(self):
        agent = build(clock=lambda: self.now)
        answer, first = ask(agent, FAQ)
        same, hit = ask(agent, FAQ)
        self.assertEqual(first.routes, ["fast"])
        self.assertEqual(first.cost, Decimal("0.00014"))
        self.assertEqual(answer, same)
        self.assertEqual((hit.hits, hit.calls, hit.cost), (1, 0, 0))
        self.assertEqual(ask(agent, FAQ, "bob")[1].calls, 1)
        self.now = 60
        self.assertEqual(ask(agent, FAQ)[1].calls, 1)

    def test_comparison_never_cached(self):
        agent = build()
        for _ in range(2):
            answer, m = ask(agent, COMPARE)
            self.assertIn("超出 60 元", answer)
            self.assertIn("超出 0 元", answer)
            self.assertEqual(m.routes, ["pro", "pro"])
            self.assertEqual((m.inputs, m.outputs, m.cost), (500, 100, Decimal("0.0035")))

    def test_window_and_cache(self):
        agent = build(rpm=1, clock=lambda: self.now)
        ask(agent, FAQ)
        self.assertEqual(ask(agent, FAQ)[1].hits, 1)
        self.now = 10
        with self.assertRaises(RateLimited) as caught:
            ask(agent, FAQ, "bob")
        self.assertEqual(caught.exception.retry_after, 50)
        self.now = 60
        self.assertEqual(ask(agent, FAQ, "bob")[1].calls, 1)

    def test_missing_usage(self):
        meter = Meter("alice")
        meter.record("fast", None)
        self.assertEqual((meter.calls, meter.unknown), (1, 1))
