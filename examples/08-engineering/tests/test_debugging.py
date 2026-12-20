import io
import unittest
from contextlib import redirect_stdout

from langsmith import tracing_context

from debug_trip import demo


class TimeTravelTests(unittest.TestCase):
    def test_replay_and_fork(self):
        with tracing_context(enabled=False), redirect_stdout(io.StringIO()):
            original, replay, fixed, events = demo()
        self.assertEqual(events, (["model", "check_hotel", "model"],
                                  ["check_hotel", "model"], ["check_hotel", "model"]))
        self.assertEqual(len({s.config["configurable"]["checkpoint_id"]
                              for s in (original, replay, fixed)}), 3)
        for snapshot, amount, over in [(original, 640, 240), (replay, 640, 240), (fixed, 460, 60)]:
            messages = snapshot.values["messages"]
            self.assertEqual(len(messages), 4)
            self.assertEqual(messages[1].tool_calls[0]["args"]["amount"], amount)
            self.assertEqual(messages[1].tool_calls[0]["id"], messages[2].tool_call_id)
            self.assertIn(f"超出 {over} 元", messages[-1].text)
        self.assertEqual(original.values["messages"][1].id, fixed.values["messages"][1].id)
