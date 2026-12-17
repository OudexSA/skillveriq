"""Read an older tree without modifying the working checkout."""
import json
import re
import tempfile
from pathlib import Path
from .analyze import analyze
from .common import git, MAX_FILE, MAX_TOTAL, MAX_FILES, SVQError
from .check import skill_docs


def compare(before, after, docs):
    def surface(items):
        entries = {}
        for item in items:
            key = (item["at"].rsplit(":", 1)[0], item.get("owner"), item["name"])
            value = (item.get("signature") or item["sig"], item.get("bases", []))
            entries.setdefault(key, []).append(value)
        return entries
    old, new = surface(before), surface(after)
    changes = []
    for key in sorted(old.keys() | new.keys(), key=str):
        if old.get(key) == new.get(key):
            continue
        path, owner, name = key
        hits = [f"{file}:{i}" for file, text in docs
                for i, line in enumerate(text.splitlines(), 1)
                if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", line)]
        changes.append(dict(change="added" if key not in old else "removed" if key not in new
                            else "signature_changed", path=path, owner=owner, name=name,
                            before=old.get(key), after=new.get(key), skill_lines=hits))
    return changes


def report(src, ev, skill=None):
    repo = Path(src["repo"])
    sha = git(["rev-parse", "--verify", src["previous"] + "^{commit}"], cwd=repo).strip()
    prefix = Path(src["root"]).relative_to(repo)
    tree = sha if str(prefix) == "." else sha + ":" + prefix.as_posix()
    entries = git(["ls-tree", "-rlz", tree], cwd=repo).split("\0")
    total = 0
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        for entry in entries[:MAX_FILES]:
            if not entry:
                continue
            head, rel = entry.split("\t", 1)
            mode, kind, oid, size = head.split()
            if kind != "blob" or not mode.startswith("100") or int(size) > MAX_FILE:
                continue
            total += int(size)
            if total > MAX_TOTAL:
                raise SVQError("previous tree too large, choose a subdirectory")
            target = (root / rel).resolve()
            if not target.is_relative_to(root) or "\\" in rel or ":" in rel:
                raise SVQError("unsafe tree path")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(git(["cat-file", "blob", oid], cwd=repo).encode())
        if len(entries) > MAX_FILES + 1:
            raise SVQError("too many entries in previous tree")
        old = analyze(dict(src, root=str(root), commit=sha))
    rows = compare(old["api"], ev["api"], skill_docs(Path(skill)) if skill else [])
    out = Path(src["work"]) / "api-changes.json"
    out.write_text(json.dumps(rows, indent=2), encoding="utf8")
    return out
