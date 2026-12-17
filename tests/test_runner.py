from test_svq import Case, GOOD
from unittest.mock import patch
from svqlib import runner


class Runtime(Case):
    @patch("shutil.which", return_value="docker")
    @patch("subprocess.run")
    def test_boundary(self, run, which):
        skill = self.skill(GOOD.replace("metadata:", 'metadata:\n  version: "1.0"'))
        rows, reason = runner.execute(skill, "demo", False)
        self.assertFalse(run.called)
        self.assertTrue(all(row["status"] == "not_run" for row in rows))
        rows, reason = runner.execute(skill, "demo", True)
        self.assertIn("demo==1.0", run.call_args_list[0].kwargs["input"].decode())
        for call in run.call_args_list[1:-1]:
            self.assertIn("--network=none", call.args[0])
            self.assertIn("--read-only", call.args[0])
        self.assertEqual(rows[-1]["status"], "passed")
