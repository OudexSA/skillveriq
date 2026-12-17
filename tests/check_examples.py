"""Integration checks. Reads source as data and runs only SkillVeriq."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "skills/skillveriq/scripts")
import svq
from svqlib import check, common


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for skill in sorted(Path("examples").iterdir()):
            if not skill.is_dir():
                continue
            meta = common.load_skill(skill)[0]["metadata"]
            work = Path(tmp) / skill.name
            if svq.main(["fetch", meta["source"], "--ref", meta["commit"], "--out", str(work)]):
                return 1
            ev = svq.load_evidence(work)
            if ev["source"]["commit"] != meta["commit"]:
                return 1
            if (skill/"claims.json").exists():
                shutil.copyfile(skill/"claims.json", work/"claims.json")
            if svq.main(["check", str(skill), "--work", str(work)]):
                return 1
            if skill.name.startswith("tinydb"):
                measure(skill, ev, Path(tmp)/"draft"/skill.name)


def measure(skill, ev, target):
    shutil.copytree(skill, target)
    baseline = (skill/"SKILL.md").read_text(encoding="utf8")
    defects = json.loads(Path("tests/bad-skills.json").read_text())
    detected = 0
    for code, expected, *level in defects:
        fence = chr(96)*3
        block = f"\n{fence}python\nfrom tinydb import TinyDB\ndb = TinyDB('test.json')\n{code}\n{fence}\n"
        (target/"SKILL.md").write_text(baseline + block, encoding="utf8")
        report = check.check(target, ev)
        line = len((baseline+block).splitlines()) - 1
        pool = report.errors if level == ["error"] else report.errors + report.warnings
        hits = [x for x in pool if x["at"] == f"SKILL.md:{line}"]
        if expected in str(hits):
            detected += 1
        else:
            print("missed", code, hits)
    print(f"Detected or flagged {detected}/{len(defects)} ({detected/len(defects):.0%})")
    if detected != len(defects):
        raise AssertionError("Missed a deliberate mistake")


if __name__ == "__main__":
    sys.exit(main())
