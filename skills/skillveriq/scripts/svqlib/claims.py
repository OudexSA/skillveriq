"""Check citation location, not the truth of prose."""
import json
import re
from pathlib import Path
from .common import git, SVQError, load_skill


def warnings_in(text):
    active = False
    for n, line in enumerate(text.splitlines(), 1):
        if re.match(r"^#{1,2}\s", line):
            active = bool(re.match(r"^#{1,2}\s+Pitfalls\b", line, re.I))
        elif active and line.strip() and not line.startswith(("#", "~~~", chr(96)*3)):
            yield n, re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", line).strip()


def verify(folder, source, report):
    path = Path(source["work"]) / "claims.json" if source and source.get("work") else None
    text = (folder / "SKILL.md").read_text(encoding="utf8", errors="replace")
    verified = set()
    if path and path.is_file():
        try:
            rows = json.loads(path.read_text(encoding="utf8"))
            if not isinstance(rows, list):
                raise ValueError("expected an array")
        except (ValueError, OSError) as exc:
            report.add("error", "claims.json", str(exc))
            return
        sha = source.get("commit")
        meta = load_skill(folder)[0].get("metadata") or {}
        for i, row in enumerate(rows, 1):
            where = f"claims.json#{i}"
            try:
                claim, rel, line, excerpt = (row[k] for k in ("claim", "file", "line", "snippet"))
                if not (isinstance(sha, str) and re.fullmatch("[a-f0-9]{40,64}", sha)
                        and row["commit"] == sha == meta.get("commit")
                        and git(["rev-parse", "HEAD"], cwd=source["repo"]).strip() == sha):
                    raise ValueError("commit mismatch")
                if not isinstance(rel, str) or any(x in ("", ".", "..") for x in rel.split("/")) or "\\" in rel:
                    raise ValueError("invalid repository path")
                if not isinstance(claim, str) or not claim.strip() or claim not in text:
                    raise ValueError("claim missing from skill")
                lines = git(["show", f"{sha}:{rel}"], cwd=source["repo"]).splitlines()
                if not (type(line) is int and 1 <= line <= len(lines) and isinstance(excerpt, str)
                        and excerpt.strip() and len(excerpt) <= 300 and excerpt in lines[line-1]):
                    raise ValueError("snippet not found at cited line")
                verified.add(claim)
            except (SVQError, ValueError, TypeError, KeyError) as exc:
                report.add("error", where, str(exc))
    for line, claim in warnings_in(text):
        report.count("behavior", claim not in verified)
        if claim not in verified:
            report.add("warning", f"SKILL.md:{line}", "غير مثبت (unverified): " + claim[:100])
