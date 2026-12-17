import unittest
from unittest.mock import patch
from test_svq import common
from svqlib import evaluate


class Eval(unittest.TestCase):
    @patch.object(evaluate, "trial")
    def test_pairs(self, trial):
        trial.side_effect = lambda a, p: dict(status="ok", tokens=5, seconds=1, answer="yes" if "demo" in p else "no")
        tasks = [dict(id="a", prompt="test", accept="yes")]
        with self.assertRaises(common.SVQError):
            evaluate.benchmark("claude", "", tasks, 2)
        data = evaluate.benchmark("codex", "demo", tasks, 3)
        self.assertEqual(data["summary"]["with"]["tokens"], 15)
        self.assertEqual(data["summary"]["without"]["success"], 0)
        self.assertEqual(data["summary"]["with"]["success"], 1)
        trial.side_effect = lambda a, p: dict(status="unavailable")
        self.assertIsNone(evaluate.benchmark("claude", "", tasks, 3)["summary"]["with"]["success"])
