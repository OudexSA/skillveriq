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

    def test_dynamic(self):
        r = self.verify("db = Dynamic(); db.search(1)", "class Dynamic:\n def __getattr__(self, k): pass")
        self.assertIn("unresolved", str(r.warnings))
