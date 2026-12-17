"""Scaffold, install, list, update-check, remove and package skills."""
from __future__ import annotations

import filecmp
import json
import os
import re
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

from .common import SVQError, load_skill, repo_files
from .fetch import latest_tag, remote_refs

AGENTS = ("claude", "codex")


EXTRA = {"cursor": ".cursor/skills", "gemini": ".gemini/skills", "antigravity": ".gemini/antigravity/skills"}


def skills_dir(agent: str, scope: str, project: str = ".") -> Path:
    if agent in EXTRA:
        if scope == "project":
            return Path(project).resolve() / (".agents/skills" if agent == "antigravity" else EXTRA[agent])
        return Path.home() / EXTRA[agent]
    if scope == "project":
        return Path(project).resolve() / (".claude/skills" if agent == "claude" else ".agents/skills")
    if agent == "claude":
        return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "skills"
    return Path.home() / ".agents" / "skills"


def backups_dir() -> Path:
    # Outside every skills folder, or the agents would load the backup as a second skill.
    return Path.home() / ".skillveriq" / "backups"


def same_tree(a: Path, b: Path) -> bool:
    fa, fb = repo_files(a, include_skipped=True), repo_files(b, include_skipped=True)
    return fa == fb and all(filecmp.cmp(a / f, b / f, shallow=False) for f in fa)


def ignore(_dir, names):
    return [n for n in names if n in {"__pycache__", ".git", ".DS_Store", "evals"} or n.endswith(".pyc")]


def stash(dest: Path, agent: str) -> Path:
    """Move an installed skill out of the way. Nothing is ever deleted."""
    base = backups_dir() / f"{dest.name}-{agent}-{time.strftime('%Y%m%d-%H%M%S')}"
    target, n = base, 1
    while target.exists():
        n += 1
        target = base.with_name(f"{base.name}-{n}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(dest), str(target))
    return target


def install(skill: str, agents, scope: str, project: str = ".", force=False, dry_run=False) -> list:
    src = Path(skill).resolve()
    for path in src.rglob("*"):
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            raise SVQError("linked files cannot be installed")
    name = load_skill(src)[0].get("name")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
        raise SVQError("the skill has no valid name")
    plan = []
    for agent in agents:
        dest = skills_dir(agent, scope, project) / name
        if dest.resolve() == src or src in dest.resolve().parents:
            raise SVQError(f"{src} is already the installed copy")
        if dest.is_symlink():
            raise SVQError(f"{dest} is a link to {os.readlink(dest)}; remove it first")
        with tempfile.TemporaryDirectory() as tmp:
            clean = Path(tmp) / name
            shutil.copytree(src, clean, ignore=ignore)
            state = "new" if not dest.exists() else "same" if same_tree(clean, dest) else "changed"
        plan.append((agent, dest, state))
    blocked = [str(d) for _, d, s in plan if s == "changed"]
    if blocked and not force and not dry_run:
        raise SVQError("a different version is already installed:\n  " + "\n  ".join(blocked)
                       + "\nCompare them, then add --force (the old copy is kept as a backup).")
    done = []
    for agent, dest, state in plan:
        row = {"agent": agent, "path": str(dest), "state": state, "backup": None}
        if not dry_run and state != "same":
            dest.parent.mkdir(parents=True, exist_ok=True)
            # Build beside the target, then rename, so that a crash cannot leave half a skill.
            with tempfile.TemporaryDirectory(prefix=".svq-", dir=dest.parent) as tmp:
                ready = Path(tmp) / name
                shutil.copytree(src, ready, ignore=ignore)
                if state == "changed":
                    row["backup"] = str(stash(dest, agent))
                os.replace(ready, dest)
        done.append(row)
    return done


def installed(scope: str, project: str = ".") -> list:
    rows = []
    for agent in (*AGENTS, *EXTRA):
        if scope == "project" and agent == "antigravity":
            continue
        base = skills_dir(agent, scope, project)
        for f in sorted(base.glob("*/SKILL.md")) if base.is_dir() else []:
            try:
                fm, _ = load_skill(f.parent)
            except SVQError:
                continue
            meta = fm.get("metadata") if isinstance(fm.get("metadata"), dict) else {}
            rows.append({"agent": agent, "name": f.parent.name, "path": str(f.parent),
                         "source": meta.get("source"), "ref": meta.get("ref"), "commit": meta.get("commit")})
    return rows


def updates(rows: list) -> list:
    cache: dict = {}
    out = []
    for r in rows:
        if not (r["source"] and r["commit"] and r["source"].startswith(("https://", "ssh://", "git@"))):
            continue
        if r["source"] not in cache:
            try:
                cache[r["source"]] = remote_refs(r["source"])
            except SVQError as e:
                cache[r["source"]] = {"error": str(e)}
        refs = cache[r["source"]]
        ref = r["ref"] or refs.get("@default")
        now = refs.get(f"refs/tags/{ref}^{{}}") or refs.get(f"refs/heads/{ref}") \
            or refs.get(f"refs/tags/{ref}") or (None if r["ref"] else refs.get("HEAD"))
        state = "unreachable" if "error" in refs else "ref is gone" if not now \
            else "current" if now == r["commit"] else "behind"
        newest = latest_tag(refs)
        if state == "current" and f"refs/tags/{ref}" in refs and newest and newest != ref:
            state = f"newer release {newest}"
        out.append(dict(r, state=state, latest=now))
    return out


def uninstall(name: str, agents, scope: str, project: str = ".") -> list:
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
        raise SVQError(f"not a skill name: {name!r}")
    done = []
    for agent in agents:
        dest = skills_dir(agent, scope, project) / name
        if dest.is_symlink():
            raise SVQError(f"{dest} is a link; remove it by hand")
        if (dest / "SKILL.md").is_file():
            done.append({"agent": agent, "path": str(dest), "backup": str(stash(dest, agent))})
    return done


def package(skill: str, out: str | None = None) -> Path:
    """Zip for upload in the Claude apps: one top-level folder."""
    src = Path(skill).resolve()
    target = Path(out) if out else src.parent / f"{src.name}.zip"
    files = [f for f in repo_files(src, include_skipped=True)
             if not ({"__pycache__", "evals"} & set(f.parts)) and f.name != ".DS_Store"]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(src / f, f"{src.name}/{f.as_posix()}")
    return target


SKELETON = """---
name: {name}
description: "<<What it lets the agent do, then: Use when ... Include the words users really type, and near misses to leave alone. Max 1024 characters.>>"
metadata:
  source: "{source}"
  ref: "{ref}"
  commit: "{commit}"
  version: "{version}"
  generator: "skillveriq"
---

# <<Title>>

<<One or two sentences: what this is, and the decision the agent must get right.>>

## Set up

<<Check whether it is already present, then the one install path that the repository recommends.>>

## Core workflow

<<Numbered steps with real commands or code for the most common job.>>

## Pitfalls

<<Behaviour that surprises people, each with the fix. Only what you saw in the sources.>>
"""


def write(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def scaffold(src: dict, ev: dict, name: str) -> Path:
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64:
        raise SVQError("name: 1-64 lowercase letters, digits and single hyphens")
    folder = Path(src["work"]) / "skill" / name
    if folder.exists():
        raise SVQError(f"{folder} already exists")
    (folder / "agents").mkdir(parents=True)

    def esc(v):
        return json.dumps(str(v or ""), ensure_ascii=False)[1:-1]
    version = next((m["version"] for m in ev["manifests"] if m["version"]), None) or src.get("latest_tag")
    write(folder / "SKILL.md", SKELETON.format(
        name=name, source=esc(src["source"]), ref=esc(src["ref"]), commit=esc(src["commit"]),
        version=esc(version or "unversioned")))
    write(folder / "agents" / "openai.yaml",
          f'interface:\n  display_name: "{name.replace("-", " ").title()}"\n'
        '  short_description: "<<25-64 characters for the Codex skill picker>>"\n'
        f'  default_prompt: "Use ${name} to <<a typical request>>"\n')
    return folder
