"""Shared helpers. Standard library only, Python 3.9+."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {
    ".git", "node_modules", "vendor", "third_party", "dist", "build", "target",
    ".venv", "venv", "__pycache__", ".tox", ".mypy_cache", ".next", "coverage",
    ".idea", ".gradle", "site-packages",
}
SKIP_NAMES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "uv.lock",
    "cargo.lock", "go.sum", "composer.lock", "gemfile.lock", "bun.lock",
}
MAX_FILE = 1_000_000
MAX_TOTAL = 60_000_000
MAX_FILES = 20_000

DOC_EXT = {".md", ".mdx", ".rst", ".txt", ".adoc", ".markdown"}
CODE_LANG = {
    ".py": "Python", ".pyi": "Python", ".js": "JavaScript", ".mjs": "JavaScript",
    ".cjs": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".go": "Go", ".rs": "Rust", ".java": "Java", ".cs": "C#", ".php": "PHP", ".kt": "Kotlin", ".rb": "Ruby",
    ".php": "PHP", ".c": "C", ".h": "C", ".cc": "C++", ".cpp": "C++", ".hpp": "C++",
    ".cs": "C#", ".swift": "Swift", ".sh": "Shell", ".bash": "Shell", ".lua": "Lua",
    ".ex": "Elixir", ".exs": "Elixir", ".scala": "Scala", ".dart": "Dart", ".zig": "Zig",
    ".jl": "Julia", ".r": "R", ".tf": "Terraform", ".vue": "Vue", ".svelte": "Svelte",
}

# Zero-width and bidirectional controls can hide text from a human reviewer.
INVISIBLE = re.compile("[\u200b\u2060\u202a-\u202e\u2066-\u2069\U000e0000-\U000e007f]")


class SVQError(Exception):
    """An expected failure that should be shown without a traceback."""


def utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def git(args: list, cwd=None, timeout: int = 300) -> str:
    """Run git with hooks, prompts and LFS downloads turned off."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
    cmd = ["git", "-c", f"core.hooksPath={os.devnull}", "-c", "core.symlinks=false",
           "-c", "core.fsmonitor=false", "-c", "protocol.ext.allow=never", *args]
    try:
        out = subprocess.run(cmd, cwd=cwd, env=env, timeout=timeout,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError:
        raise SVQError("git is not installed or not on PATH") from None
    except subprocess.TimeoutExpired:
        raise SVQError(f"git {args[0]} timed out after {timeout}s") from None
    if out.returncode:
        msg = out.stderr.decode("utf-8", "replace").strip()
        raise SVQError(f"git {args[0]} failed: {msg[-600:]}")
    return out.stdout.decode("utf-8", "replace")


def read_text(path: Path, limit: int = MAX_FILE) -> str | None:
    """Return the text, or None for binary, oversized, linked or unreadable files."""
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
            return None
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\0" in raw[:8192]:
        return None
    return raw.decode("utf-8", "replace")


def is_minified(path: Path, text: str) -> bool:
    if ".min." in path.name:
        return True
    return path.suffix in {".js", ".css", ".mjs"} and len(text) > 20_000 \
        and len(text) / (text.count("\n") + 1) > 400


def repo_files(root: Path, include_skipped: bool = False) -> list:
    """Relative paths of regular files, sorted, never following links."""
    out = []
    for base, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = sorted(
            d for d in dirs
            if d != ".git" and (include_skipped or d.lower() not in SKIP_DIRS)
            and not os.path.islink(os.path.join(base, d)))
        for name in sorted(names):
            p = Path(base, name)
            if not p.is_symlink():
                out.append(p.relative_to(root))
    return out


def kind_of(rel: Path) -> str:
    """Classify a file as code, tests, changelog, docs or config."""
    low = rel.as_posix().lower()
    name = rel.name.lower()
    if re.match(r"(changelog|changes|history|news|releases?|release[-_]notes)\b", name) \
            or "/changelog" in "/" + low or "/release-notes/" in "/" + low:
        return "changelog"
    if re.search(r"(^|/)(tests?|__tests__|spec|testdata|fixtures)/", low) \
            or re.search(r"(^test_|_test\.|\.test\.|\.spec\.|^conftest\.py$)", name):
        return "tests"
    if rel.suffix.lower() in DOC_EXT or name in {"readme", "license"}:
        return "docs"
    if rel.suffix.lower() in CODE_LANG:
        return "code"
    return "config"


def iter_texts(root: Path):
    """Yield (relative path, kind, text) within the size budget, useful files first."""
    order = {"docs": 0, "code": 1, "config": 2, "tests": 3, "changelog": 4}
    files = [f for f in repo_files(root) if f.name.lower() not in SKIP_NAMES]
    files.sort(key=lambda f: (order[kind_of(f)], len(f.parts), f.as_posix()))
    total = 0
    for rel in files[:MAX_FILES]:
        text = read_text(root / rel)
        if text is None or is_minified(rel, text):
            continue
        total += len(text)
        if total > MAX_TOTAL:
            return
        yield rel, kind_of(rel), text


# --- frontmatter -----------------------------------------------------------

def split_frontmatter(text: str):
    """Return (frontmatter text, body, number of lines before the body)."""
    text = text.lstrip("\ufeff")
    m = re.match(r"---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", text, re.S)
    if not m:
        return None, text, 0
    return m.group(1), text[m.end():], text[:m.end()].count("\n")


def _scalar(raw: str, key: str, problems: list) -> str:
    raw = raw.strip()
    if raw[:1] == '"':
        try:
            return json.loads(raw)
        except ValueError:
            problems.append(f"`{key}`: malformed double-quoted value")
            return raw.strip('"')
    if raw[:1] == "'":
        if len(raw) < 2 or raw[-1] != "'":
            problems.append(f"`{key}`: malformed single-quoted value")
        return raw.strip("'").replace("''", "'")
    if re.search(r":(\s|$)", raw) or " #" in raw or raw[:1] in tuple("[]{}&*!|>%@`"):
        problems.append(f"`{key}`: quote this value, as YAML would misread it "
                        "(it has ': ', ' #' or a leading special character)")
    return raw


def parse_frontmatter(block: str):
    """Parse the YAML subset that skills use. Returns (data, problems)."""
    data: dict = {}
    problems: list = []
    lines = block.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"([A-Za-z_][\w-]*):(?:[ \t]+(.*)|[ \t]*)$", line)
        if not m:
            problems.append(f"cannot parse frontmatter line: {line.strip()[:80]!r}")
            continue
        key, raw = m.group(1), (m.group(2) or "").strip()
        if key in data:
            problems.append(f"`{key}` appears twice")
        nested = []
        while i < len(lines) and (not lines[i].strip() or lines[i][:1] in " \t"):
            nested.append(lines[i])
            i += 1
        if re.fullmatch(r"[|>][+-]?", raw):
            parts = [n.strip() for n in nested]
            data[key] = ("\n" if raw[0] == "|" else " ").join(parts).strip()
        elif raw:
            joined = " ".join([raw] + [n.strip() for n in nested if n.strip()])
            data[key] = _scalar(joined, key, problems)
        else:
            sub: dict = {}
            for n in nested:
                if not n.strip() or n.lstrip().startswith("#"):
                    continue
                mm = re.match(r"\s+([\w.-]+):[ \t]+(.*)$", n)
                if mm:
                    sub[mm.group(1)] = _scalar(mm.group(2), f"{key}.{mm.group(1)}", problems)
                else:
                    problems.append(f"cannot parse line under `{key}`: {n.strip()[:80]!r}")
            data[key] = sub
    return data, problems


def load_skill(skill_dir: Path):
    """Return (frontmatter dict, body) for an installed or draft skill."""
    text = read_text(skill_dir / "SKILL.md")
    if text is None:
        raise SVQError(f"no readable SKILL.md in {skill_dir}")
    block, body, _ = split_frontmatter(text)
    return (parse_frontmatter(block)[0] if block is not None else {}), body
