import shutil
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
        r = self.verify("db = Dynamic(); db.find(1)", "class Dynamic:\n def __getattr__(self, k): pass")
        self.assertIn("unresolved", str(r.warnings))

    PROXY = ("from .typing import hint\nclass Table:\n def insert(self, x): pass\n"
             "def wrap(c): return c\nTableBase: type = wrap(Table)\n"
             "class DB(TableBase):\n def __getattr__(self, k): return getattr(Table(), k)\n")

    def test_dynamic_invented_method(self):
        """A forwarding class must not hide a method that exists nowhere."""
        r = self.verify("db = DB(); db.insert(1)\ndb.find_one(1)", self.PROXY)
        self.assertIn("find_one", str(r.errors))
        self.assertNotIn("DB.insert", str(r.errors))
        self.assertIn("defined in Table", str(r.warnings))

    def test_dynamic_allowed(self):
        (self.repo / "extra.py").write_text(self.PROXY, encoding="utf8")
        self.commit()
        ev = svq.load_evidence(self.work())
        r = check.check(self.skill(GOOD + "\n```python\ndb = DB(); db.find_one(1)\n```\n"), ev, ["find_one"])
        self.assertNotIn("find_one", str(r.errors + r.warnings))

    def test_external_base_stays_a_warning(self):
        """Inherited methods of other packages are real, although the repository never names them."""
        for source in ("import requests\nclass DB(requests.Session): pass",
                       "from x import declarative\nBase = declarative()\nclass DB(Base): pass",
                       "from x import declarative\ndef make(): return declarative()\n"
                       "Base = make()\nclass DB(Base): pass",
                       "class DB(dict):\n def __getattr__(self, k): pass"):
            shutil.rmtree(self.tmp / "work", ignore_errors=True)
            r = self.verify("db = DB(); db.mount_adapter(1)", source)
            self.assertNotIn("mount_adapter", str(r.errors), source)
            self.assertIn("outside the repository", str(r.warnings), source)
