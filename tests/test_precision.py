from test_svq import Case, GOOD, svq, check


class Precision(Case):
    def verify(self, code, source=""):
        (self.repo / "extra.py").write_text(source, encoding="utf8")
        self.commit()
        ev = svq.load_evidence(self.work())
        return check.check(self.skill(GOOD + "\n```python\n" + code + "\n```\n"), ev)

    def test_receiver(self):
        r = self.verify("db = Child(); db.split(); db.search(1, fake=True); db.insert(1)",
                        "class Base:\n def search(self, x): pass\n def insert(self,x): pass\n"
                        "class Child(Base): pass\nclass Other:\n def split(self): pass")
        self.assertIn("split", str(r.errors))
        self.assertIn("fake", str(r.errors))
        self.assertNotIn("insert", str(r.errors))

    def test_binding(self):
        r = self.verify("contains(1,2,3,4,5,6); f(1, b=2); f(a=2); f(2, 3)",
                        "class Table:\n def contains(self, cond=None, *, doc_id=None): pass\n"
                        "def f(a, /, *, b): pass")
        self.assertEqual(len(r.errors), 3, r.errors)
        self.assertIn("contains", str(r.errors))

    def test_citations(self):
        import json
        ev = svq.load_evidence(self.work())
        sha = ev["source"]["commit"]
        draft = self.skill(GOOD.replace("{commit}", sha) + "\n## Pitfalls\n- Keep notes.\n")
        self.assertIn("unverified", str(check.check(draft, ev).warnings))
        path = self.tmp / "work/claims.json"
        row = dict(claim="Keep notes.", file="notable/store.py", line=2, snippet="Keeps notes", commit=sha)
        path.write_text(json.dumps([row]))
        self.assertFalse(check.check(draft, ev).warnings)
        for field, value in [("line", 1), ("commit", "0"*40), ("file", "../bad")]:
            path.write_text(json.dumps([{**row, field: value}]))
            self.assertTrue(check.check(draft, ev).errors)

    def test_coverage(self):
        r = self.verify("db = Dynamic(); db.split()", "class Dynamic:\n def __getattr__(self, k): pass")
        self.assertEqual(r.coverage()["runtime"]["percent"], 0)
        self.assertGreater(r.coverage()["signatures"]["skipped"], 0)
        self.assertEqual(len(r.coverage()), 6)

    def test_reason_required(self):
        from test_svq import run
        skill = self.skill()
        (skill/"exceptions.json").write_text('{"fake":""}')
        self.assertEqual(run("check", skill)[0], 2)

    def test_dynamic(self):
        r = self.verify("db = Dynamic(); db.search(1)", "class Dynamic:\n def __getattr__(self, k): pass")
        self.assertIn("unresolved", str(r.warnings))
