#!/usr/bin/env python3
"""skillveriq command line. Python 3.9+ and git; no other dependencies.

It never runs code from the repository it reads.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from svqlib import analyze as analyze_mod  # noqa: E402
from svqlib import check as check_mod  # noqa: E402
from svqlib import fetch as fetch_mod  # noqa: E402
from svqlib import install as install_mod  # noqa: E402
from svqlib.common import SVQError, utf8_stdio  # noqa: E402


def load_evidence(work: str) -> dict:
    p = Path(work) / "evidence.json"
    if not p.is_file():
        raise SVQError(f"no evidence.json in {work} (run `fetch` first)")
    ev = json.loads(p.read_text(encoding="utf-8"))
    ev["source"]["work"] = str(p.parent)
    ev["source"]["repo"] = ev["source"]["root"]
    return ev


def cmd_fetch(a):
    src = fetch_mod.fetch(a.source, a.ref, a.subdir, a.out, a.since)
    ev = analyze_mod.run(src)
    print(f"work:   {src['work']}\nrepo:   {src['root']}\ncommit: {src['commit']}\n"
          f"brief:  {src['work']}/brief.md   (read this first)")
    if src.get("latest_tag") and not src.get("is_release"):
        print(f"NOTE: this is not the released version {src['latest_tag']}. If users install a package, "
              "fetch again with --ref release so that the skill matches what they get.")
    if a.since:
        from svqlib.changes import report
        src.setdefault("previous", a.since)
        print("API changes:", report(src, ev, a.skill))
    if src.get("changes"):
        print(f"changes since {a.since[:12]}: {src['changes']}")
    if ev["existing_skills"]:
        print("NOTE: the repository already contains skills: " + ", ".join(ev["existing_skills"][:5]))
    if ev["alerts"]:
        print(f"NOTE: {len(ev['alerts'])} suspicious lines; see the brief")


def cmd_scaffold(a):
    print(install_mod.scaffold(fetch_mod.load_source(a.work), load_evidence(a.work), a.name))


def cmd_check(a):
    ev = load_evidence(a.work) if a.work else None
    exceptions = Path(a.skill) / "exceptions.json"
    if exceptions.exists():
        data = json.loads(exceptions.read_text(encoding="utf8"))
        if not isinstance(data, dict) or any(not k or not isinstance(v, str) or not v.strip()
                                             for k, v in data.items()):
            raise SVQError("exceptions.json requires an explanation for each name")
        a.allow.extend(data)
    rep = check_mod.check(a.skill, ev, a.allow)
    if a.json:
        print(json.dumps({"errors": rep.errors, "warnings": rep.warnings, "claims": rep.claims,
                          "proven": rep.proven, "sections": rep.coverage()}, indent=1, ensure_ascii=False))
    else:
        print(check_mod.render(rep, bool(ev)))
    return 1 if rep.errors or (a.strict and rep.warnings) else 0


def agents_of(a):
    selected = {}
    for group in a.agent or ["both"]:
        targets = {"both": install_mod.AGENTS, "all": (*install_mod.AGENTS, *install_mod.EXTRA)}
        for name in targets.get(group, (group,)):
            directory = install_mod.skills_dir(name, a.scope, a.project).resolve()
            selected.setdefault(directory, name)
    return list(selected.values())


def doctor(a):
    import shutil
    import os
    git = shutil.which("git")
    print("Python", sys.version.split()[0], sys.executable)
    print("Git", git or "missing")
    failed = not git or sys.version_info < (3, 9)
    for agent in (*install_mod.AGENTS, *install_mod.EXTRA):
        folder = install_mod.skills_dir(agent, a.scope, a.project)
        existing = next(p for p in (folder, *folder.parents) if p.exists())
        writable = existing.is_dir() and os.access(existing, os.W_OK)
        failed |= not writable
        print(agent, folder, "writable" if writable else "unavailable")
    return int(failed)


def cmd_install(a):
    rep = check_mod.check(a.skill)
    if rep.errors:
        print(check_mod.render(rep, False))
        raise SVQError("not installed: fix the errors above")
    for r in install_mod.install(a.skill, agents_of(a), a.scope, a.project, a.force, a.dry_run):
        verb = "would be " if a.dry_run else ""
        state = {"new": "installed", "same": "already up to date", "changed": "replaced"}[r["state"]]
        print(f"{r['agent']:6} {verb}{state}: {r['path']}" + (f"  (backup: {r['backup']})" if r["backup"] else ""))


def cmd_list(a):
    rows = install_mod.installed(a.scope, a.project)
    if a.updates:
        rows = install_mod.updates(rows)
    if a.json:
        print(json.dumps(rows, indent=1, ensure_ascii=False))
        return
    for r in rows:
        tail = f"  [{r['state']}]" if a.updates else ""
        print(f"{r['agent']:6} {r['name']}  {r['source'] or '-'} @ {(r['commit'] or '-')[:12]}{tail}")
    if not rows:
        print("nothing found")


def cmd_uninstall(a):
    if not a.agent:
        for name in install_mod.EXTRA:
            folder = install_mod.skills_dir(name, a.scope, a.project)
            if folder in [install_mod.skills_dir(n, a.scope, a.project) for n in install_mod.AGENTS]:
                continue
            if (folder / a.name / "SKILL.md").is_file():
                print(f"warning: copy remains in {name}. Use --agent {name} to remove it.")
    rows = install_mod.uninstall(a.name, agents_of(a), a.scope, a.project)
    for r in rows:
        print(f"{r['agent']:6} removed {r['path']}  (backup: {r['backup']})")
    if not rows:
        print("not installed")


def cmd_package(a):
    rep = check_mod.check(a.skill)
    if rep.errors:
        print(check_mod.render(rep, False))
        raise SVQError("not packaged: fix the errors above")
    print(install_mod.package(a.skill, a.out))


def main(argv=None) -> int:
    utf8_stdio()
    p = argparse.ArgumentParser(prog="svq", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    from svqlib import runner
    s = sub.add_parser("run", help="run reviewed examples in offline containers")
    s.add_argument("skill")
    s.add_argument("--package", required=True)
    s.add_argument("--approve", action="store_true", help="approve install and container execution")
    s.set_defaults(run=runner.command)

    from svqlib import evaluate
    s = sub.add_parser("eval", help="send reviewed tasks and skill text to agent CLIs")
    s.add_argument("skill")
    s.add_argument("tasks")
    s.add_argument("--provider", choices=["claude", "codex", "both"], default="both")
    s.add_argument("--repeats", type=int, default=3)
    s.set_defaults(run=evaluate.command)

    s = sub.add_parser("fetch", help="download a repository and extract evidence")
    s.add_argument("source", help="owner/repo, https link (also /tree/branch/folder), git@host:path, or folder")
    s.add_argument("--ref", help="branch, tag, commit, or `release` for the newest stable version tag")
    s.add_argument("--subdir", default="", help="only this folder (for monorepos)")
    s.add_argument("--out", help="work folder (default: a new temporary folder)")
    s.add_argument("--since", help="also list what changed since this commit")
    s.add_argument("--skill", help="locate affected lines when using --since")
    s.set_defaults(run=cmd_fetch)

    s = sub.add_parser("scaffold", help="create the skill folder with its provenance filled in")
    s.add_argument("work")
    s.add_argument("--name", required=True)
    s.set_defaults(run=cmd_scaffold)

    s = sub.add_parser("check", help="validate the format; with --work, also check every claim")
    s.add_argument("skill")
    s.add_argument("--work", help="work folder from `fetch`")
    s.add_argument("--allow", action="append", default=[], metavar="ITEM",
                   help="accept a name, flag or link that you verified elsewhere (repeatable)")
    s.add_argument("--strict", action="store_true", help="fail on warnings too")
    s.add_argument("--json", action="store_true")
    s.set_defaults(run=cmd_check)

    def where(s):
        s.add_argument("--scope", choices=("user", "project"), default="user")
        s.add_argument("--project", default=".", help="project folder for --scope project")

    s = sub.add_parser("doctor", help="check Python, Git and agent directories")
    where(s)
    s.set_defaults(run=doctor)

    s = sub.add_parser("install", help="install into one or more agent directories")
    s.add_argument("skill")
    s.add_argument("--agent", choices=(*install_mod.AGENTS, *install_mod.EXTRA, "both", "all"), action="append")
    where(s)
    s.add_argument("--force", action="store_true", help="replace a different version, keeping a backup")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(run=cmd_install)

    s = sub.add_parser("list", help="list installed skills")
    where(s)
    s.add_argument("--updates", action="store_true", help="compare with the source repositories")
    s.add_argument("--json", action="store_true")
    s.set_defaults(run=cmd_list)

    s = sub.add_parser("uninstall", help="move an installed skill to the backup folder")
    s.add_argument("name")
    s.add_argument("--agent", choices=(*install_mod.AGENTS, *install_mod.EXTRA, "both", "all"), action="append")
    where(s)
    s.set_defaults(run=cmd_uninstall)

    s = sub.add_parser("package", help="make a zip to upload in the Claude apps")
    s.add_argument("skill")
    s.add_argument("--out")
    s.set_defaults(run=cmd_package)

    a = p.parse_args(argv)
    try:
        return a.run(a) or 0
    except SVQError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
