"""Only trusted install recipes run during the networked build phase."""
import json
import re
import shutil
import subprocess
import uuid
from .check import blocks
from .common import load_skill, SVQError
from pathlib import Path


def recipe(package, version):
    if not re.fullmatch(r"\d+(?:\.\d+)+(?:[ab]|rc)?\d*", version):
        raise SVQError("expected an exact numeric release")
    if package == "pup":
        if version != "0.4.0":
            raise SVQError("pup runner supports 0.4.0")
        return """FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl jq unzip
RUN curl -fsSL https://github.com/ericchiang/pup/releases/download/v0.4.0/pup_v0.4.0_linux_amd64.zip -o /tmp/p.zip && unzip /tmp/p.zip pup -d /usr/local/bin && chmod 755 /usr/local/bin/pup
"""
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", package):
        raise SVQError("invalid PyPI package")
    return f"FROM python:3.12-slim\nRUN pip install --only-binary=:all: {package}=={version}\n"


def invoke(cmd, data, timeout):
    subprocess.run(cmd, input=data.encode(), stdout=subprocess.DEVNULL,
                   check=True, timeout=timeout)


def execute(skill, package, approved):
    meta, body = load_skill(Path(skill))
    version = (meta.get("metadata") or {}).get("version", "")
    cases = [(lang, line, code) for lang, line, code in blocks(body) if lang != "inline"]
    rows = [dict(line=line, language=lang, status="not_run") for lang, line, _ in cases]
    if not approved or not shutil.which("docker"):
        return rows, "approval required (--approve)" if not approved else "Docker unavailable"
    image = "svq-" + uuid.uuid4().hex
    try:
        invoke(["docker", "build", "-t", image, "-"], recipe(package, version), 300)
    except (OSError, subprocess.SubprocessError):
        return rows, "image build failed"
    try:
        for row, (lang, _, code) in zip(rows, cases):
            if re.match(r"^\s*(?:python\w* -m )?pip install ", code):
                row["reason"] = "installation handled by image build"
                continue
            if lang in ("python", "py"):
                program = ["python", "-I", "-"]
            elif lang in ("bash", "sh", "shell"):
                program = ["bash", "-eo", "pipefail"]
            else:
                row["reason"] = "unsupported language"
                continue
            name = "example-" + uuid.uuid4().hex
            cmd = ["docker", "run", "--rm", "--name", name, "-i", "--network=none",
                   "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                   "--user=65534:65534", "--pids-limit=64", "--memory=256m", "--cpus=1",
                   "--tmpfs=/tmp:rw,noexec,nosuid,size=32m", "-w", "/tmp", image, *program]
            try:
                invoke(cmd, code, 30)
                row["status"] = "passed"
            except subprocess.TimeoutExpired:
                subprocess.run(["docker", "rm", "-f", name], stdout=subprocess.DEVNULL)
                row.update(status="failed", reason="timeout")
            except subprocess.CalledProcessError as exc:
                row.update(status="not_run" if exc.returncode in (125, 126, 127) else "failed",
                           exit_code=exc.returncode)
    finally:
        subprocess.run(["docker", "image", "rm", image], stdout=subprocess.DEVNULL)
    return rows, None


def command(a):
    rows, reason = execute(a.skill, a.package, a.approve)
    print(json.dumps(dict(examples=rows, reason=reason), indent=2))
    return int(bool(reason) or not rows or any(
        row["status"] != "passed" and not row.get("reason", "").startswith("installation") for row in rows))
