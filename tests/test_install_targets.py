from test_svq import Case, run


class Targets(Case):
    def test_repeat_and_warning(self):
        code, result = run("install", self.skill(), "--agent", "claude", "--agent", "cursor")
        self.assertEqual(code, 0, result)
        self.assertNotIn("codex", result)
        self.assertIn("copy remains in cursor", run("uninstall", "notable-notes")[1])

    def test_every_target(self):
        code, result = run("install", self.skill(), "--agent", "all")
        self.assertEqual(code, 0, result)
        self.assertEqual(result.count("installed:"), 5)
        code, shared = run("install", self.skill(), "--agent", "all", "--scope", "project",
                           "--project", self.tmp)
        self.assertEqual(code, 0, shared)
        self.assertEqual(shared.count("installed:"), 4)

    def test_doctor(self):
        code, result = run("doctor")
        self.assertEqual(code, 0)
        for key in ("Python", "Git", "cursor", "codex", "antigravity"):
            self.assertIn(key, result)
