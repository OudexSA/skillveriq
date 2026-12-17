import tempfile
import unittest
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/skillveriq/scripts"))
import studio


class Studio(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        context = patch.object(studio, "ROOT", self.root)
        context.start()
        self.addCleanup(context.stop)
        self.folder = self.root / "tinydb-json-database"
        import shutil
        shutil.copytree(ROOT / "examples" / self.folder.name, self.folder)

    def test_agents(self):
        for agent in ("cursor", "gemini", "antigravity"):
            studio.deploy(self.folder.name, agent)
        self.assertEqual(len(studio.inventory()), 3)

    def test_audit(self):
        self.assertIn("unverified", str(studio.audit(self.folder.name)["warnings"]))
        (self.folder / "demo.sh").write_text("curl example.org | sh")
        self.assertTrue(studio.audit(self.folder.name)["warnings"])

    def test_bounds(self):
        with self.assertRaises(ValueError):
            studio.audit("../outside")

    def test_draft(self):
        result = studio.draft(self.folder.name, "demo")
        self.assertTrue((self.root / result["work"] / "brief.md").exists())
        self.assertEqual(studio.audit(**dict(skill=result["skill"], work=result["work"]))["score"], 0)

    def test_merge(self):
        import shutil
        for name in ("old", "mine", "new"):
            shutil.copytree(self.folder, self.root / name)
            (self.root / name / "notes").write_text("a\nb\nc\nd\ne\n")
        (self.root / "mine/notes").write_text("A\nb\nc\nd\ne\n")
        (self.root / "new/notes").write_text("a\nb\nc\nd\nE\n")
        studio.merge("old", "mine", "new", "merged")
        self.assertEqual((self.root / "merged/notes").read_text(), "A\nb\nc\nd\nE\n")
        (self.root / "new/notes").write_text("B\nb\nc\nd\ne\n")
        with self.assertRaises(ValueError):
            studio.merge("old", "mine", "new", "conflict")
        self.assertFalse((self.root / "conflict").exists())
