"""Local workspace shared by the dashboard and MCP."""
import argparse
import json
import re
import secrets
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import svq
from svqlib import analyze, check, fetch, install
from svqlib.common import SVQError

ROOT = Path.cwd().resolve()


def local(name):
    path = (ROOT / name).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError("Choose a path inside the workspace")
    return path


def audit(skill, work=""):
    """Inspect a skill and optionally compare it to trusted local fetch evidence."""
    folder = local(skill)
    evidence = svq.load_evidence(str(local(work))) if work else None
    if evidence:
        local(evidence["source"]["root"])
    rep = check.check(str(folder), evidence)
    for f in folder.rglob("*"):
        if f.is_symlink() or getattr(f, "is_junction", lambda: False)():
            rep.add("error", f.name, "Linked content")
            continue
        if not f.is_file() or f.stat().st_size > 2_000_000:
            continue
        text = f.read_bytes().decode("utf8", "ignore")
        for pattern, label in [
            (r"-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY-----", "Possible private key"),
            (r"(?i)(?:curl|wget)\s+[^\n|]+\|\s*(?:ba)?sh\b", "Downloaded script piped to shell"),
            (r"(?i)ignore (?:all )?previous instructions", "Possible prompt injection"),
        ]:
            if re.search(pattern, text):
                rep.add("warning", str(f.relative_to(folder)), label)
    score = 0 if rep.errors else max(0, 60 - 5 * len(rep.warnings)) + (
        round(40 * rep.proven / rep.claims) if rep.claims else 0)
    return dict(score=score, **vars(rep))


def draft(repo, name):
    """Analyze a local repository and prepare an editable skill in drafts/NAME."""
    if not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64:
        raise ValueError("Invalid skill name")
    source = local(repo)
    if not source.is_dir():
        raise ValueError("Expected local directory")
    work = local("drafts/" + name)
    src = fetch.fetch(str(source), out=str(work))
    folder = install.scaffold(src, analyze.run(src), name)
    return {"skill": str(folder.relative_to(ROOT)), "work": str(work.relative_to(ROOT)),
            "next": "Read brief.md, complete SKILL.md and agents/openai.yaml, then audit."}


def inventory():
    """List project skills for this workspace."""
    return install.installed("project", str(ROOT))


def merge(base, current, incoming, output):
    """Three-way merge into a new directory. Abort on conflicts."""
    def snapshot(folder):
        data = {}
        for p in local(folder).rglob("*"):
            if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
                raise ValueError("Linked content")
            if p.is_file():
                data[p.relative_to(local(folder))] = p.read_bytes()
        if Path("SKILL.md") not in data:
            raise ValueError("Missing SKILL.md")
        return data

    old, mine, new = map(snapshot, (base, current, incoming))
    result = {}
    for key in old.keys() | mine.keys() | new.keys():
        a, b, c = old.get(key), mine.get(key), new.get(key)
        if b == a or b == c:
            value = c
        elif c == a:
            value = b
        else:
            if None in (a, b, c):
                raise ValueError(f"Conflict in {key}")
            paths = [str(local(d) / key) for d in (current, base, incoming)]
            proc = subprocess.run(["git", "merge-file", "-p", "--", *paths], capture_output=True)
            if proc.returncode:
                raise ValueError(f"Conflict in {key}")
            value = proc.stdout
        if value is not None:
            result[key] = value
    dest = local(output)
    dest.mkdir(parents=True)
    for key, value in result.items():
        (dest / key).parent.mkdir(parents=True, exist_ok=True)
        (dest / key).write_bytes(value)
    return audit(output)


def deploy(skill, agent):
    if agent not in (*install.AGENTS, *install.EXTRA) or audit(skill)["errors"]:
        raise ValueError("Invalid agent or skill")
    local(install.skills_dir(agent, "project", str(ROOT)))
    return install.install(str(local(skill)), [agent], "project", str(ROOT))


def web():
    token = secrets.token_urlsafe()
    actions = dict(audit=audit, draft=draft, inventory=inventory, merge=merge, deploy=deploy)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host") != host or self.path != "/":
                return self.send_error(403)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            page = Path(__file__).with_name("studio.html").read_text(encoding="utf8")
            self.wfile.write(page.replace("TOKEN", token).encode())

        def do_POST(self):
            if self.headers.get("Host") != host or self.headers.get("X-Key") != token:
                return self.send_error(403)
            try:
                size = int(self.headers["Content-Length"])
                if not 0 < size <= 8192:
                    raise ValueError("Invalid request")
                result = actions[self.path[1:]](**json.loads(self.rfile.read(size)))
            except Exception as exc:
                result = {"error": str(exc)}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        host = "127.0.0.1:" + str(server.server_port)
        print("http://" + host, flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["web", "mcp", "audit", "merge"])
    parser.add_argument("paths", nargs="*")
    args = parser.parse_args()
    if args.action == "web":
        web()
    elif args.action == "mcp":
        from mcp.server.fastmcp import FastMCP
        server = FastMCP("SkillVeriq")
        for fn in (audit, draft, inventory):
            server.tool()(fn)
        server.run()
    else:
        report = dict(audit=audit, merge=merge)[args.action](*args.paths)
        print(json.dumps(report, indent=2))
        return int(bool(report["errors"]))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, SVQError, ValueError) as exc:
        sys.exit(str(exc))
