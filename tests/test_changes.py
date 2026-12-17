import json
from test_svq import Case, run, common


class Changes(Case):
    def test_local_diff(self):
        old = common.git(["rev-parse", "HEAD"], cwd=self.repo).strip()
        path = self.repo / "notable/store.py"
        path.write_text(path.read_text().replace("tag=None", "query") + "\ndef extra(): pass\n")
        self.commit()
        out = self.tmp / "delta"
        code, info = run("fetch", self.repo, "--since", old, "--skill", self.skill(), "--out", out)
        self.assertEqual(code, 0, info)
        rows = json.loads((out/"api-changes.json").read_text())
        self.assertTrue(any(r["change"] == "signature_changed" and r["skill_lines"] for r in rows))
        self.assertTrue(any(r["change"] == "added" for r in rows))
