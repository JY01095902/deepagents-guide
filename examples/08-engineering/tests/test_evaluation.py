import unittest
from unittest.mock import Mock

from langchain_core.messages import AIMessage
from langsmith import tracing_context

from evaluate import evaluate, fixture, load_cases
from evals.scorers import score_tools


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(tracing_context(enabled=False))
        self.case = load_cases()[0]

    def test_demo_metrics(self):
        rows = [evaluate(c, fixture(c["id"])) for c in load_cases()]
        self.assertEqual(sum(r["selection"] for r in rows), 5)
        self.assertEqual([r["arguments"] for r in rows if r["arguments"] is not None],
                         [False, True, True])
        self.assertEqual([r["id"] for r in rows if not r["exact"]], ["hz", "unknown"])
        self.assertFalse(any("agent_error" in r for r in rows))

    def test_extra_call_fails(self):
        calls = self.case["expected"]
        self.assertFalse(score_tools(calls, calls * 2)["exact"])
        self.assertFalse(score_tools([], calls)["selection"])

    def test_judge(self):
        judge = Mock()
        judge.invoke.return_value = AIMessage(content='{"accuracy":0,"coverage":1,"clarity":1,"reason":"房费错误"}')
        row = evaluate(self.case, fixture("hz"), judge)
        self.assertEqual(row["judge"]["total"], 2)
        self.assertIn("640", judge.invoke.call_args.args[0][1][1])

    def test_bad_judgments_are_not_zero_scores(self):
        for response in [TimeoutError(), AIMessage(content="非 JSON"),
                         AIMessage(content='{"accuracy":3,"coverage":2,"clarity":1,"reason":"越界"}')]:
            judge = Mock()
            judge.invoke.side_effect = [response]
            row = evaluate(self.case, fixture("hz"), judge)
            self.assertIn("judge_error", row)
            self.assertNotIn("judge", row)
