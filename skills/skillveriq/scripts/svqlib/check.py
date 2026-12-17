"""Check a skill: is it well formed, safe, and true to the repository?

Grounding means that every flag, name, import, package and link that the skill
states can be found in the repository. It catches the most damaging defect in a
generated skill: confident instructions for an interface that does not exist.
"""
from __future__ import annotations

import ast
import builtins
import datetime
import re
import shlex
import sys
from pathlib import Path

from .common import (INVISIBLE, iter_texts, parse_frontmatter, read_text, repo_files,
                     split_frontmatter)

SPEC_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
PLACEHOLDER = re.compile(r"<<\w[^>\n]*>>|\bTODO:|\bFIXME\b|(?i:\blorem ipsum\b)")
SECRET = re.compile(r"\b(sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|"
                    r"xox[abpr]-[A-Za-z0-9-]{20,}|AIza[0-9A-Za-z_-]{35})|-----BEGIN [A-Z ]*PRIVATE KEY")
DANGER = [
    (re.compile(r"\b(curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(ba|z|da)?sh\b"), "pipes a download into a shell"),
    (re.compile(r"\brm\s+-\w*r\w*f?\w*\s+(/|~|\$HOME)(\s|$)"), "deletes a home or root folder"),
    (re.compile(r"\bsudo\s"), "uses sudo"),
    (re.compile(r"--dangerously-\w[\w-]*|--no-verify\b"), "turns off a safety check"),
]
SHELL = {"bash", "sh", "shell", "console", "zsh", "terminal", "shell-session"}
FOREIGN = set("""pip pip3 npm pnpm yarn bun git docker podman curl wget cargo go brew apt apt-get dnf
 yum apk pacman choco winget scoop conda mamba poetry pipx uv make cmake cd mkdir rm cp mv ls cat echo
 export set source chmod chown sudo grep sed awk jq head tail sort uniq wc xargs find tee tar unzip
 python python3 py node deno ruby gem bundle java mvn gradle kubectl helm terraform ssh scp rsync diff
 test printf touch sleep kill ps env which claude codex gh tr cut openssl true false read exit for while
 do done if then else fi time column rg fd less sqlite3 psql mktemp pwd""".split())
RUNNERS = {"npx", "bunx", "uvx", "time", "sudo", "exec", "command"}
INSTALL = [
    (re.compile(r"\b(?:pip3?|uv pip|pipx|uv tool|poetry|uv)\s+(?:install|add)\s+(.+)"), "pypi"),
    (re.compile(r"\b(?:npm|pnpm|yarn|bun)\s+(?:install|i|add)\s+(.+)"), "npm"),
    (re.compile(r"\b(?:brew|cargo|gem|go)\s+install\s+(.+)"), "other"),
]
PY_BUILTIN = set(dir(builtins))
for _t in (str, bytes, list, dict, set, tuple, int, float, object, Path, BaseException,
           datetime.datetime, datetime.date, datetime.timedelta, type(sys.stdout), type(iter([])), type(re.compile("")), type(re.match("", ""))):
    PY_BUILTIN |= set(dir(_t))
# sys.stdlib_module_names needs Python 3.10; the short list covers what examples use.
STDLIB = set(getattr(sys, "stdlib_module_names", ())) | set("""asyncio collections contextlib copy csv
 datetime functools io itertools json logging math os pathlib random re shutil subprocess sys
 tempfile threading time typing unittest urllib uuid""".split())
JS_COMMON = set("""log error warn then catch finally json text stringify parse keys values entries
 assign freeze push slice splice concat join split map filter reduce forEach find some every
 includes indexOf replace trim test exec toString fetch resolve reject from isArray flat sort
 existsSync readFileSync writeFileSync readFile writeFile equal strictEqual deepEqual listen
 println Println Printf Sprintf Errorf Fatal Error unwrap expect into clone iter collect
 to_string as_str is_some is_none""".split())


class Corpus:
    """Word and flag index of the repository."""

    def __init__(self, root: Path):
        self.words, self.code, self.old, self.flags, self.urls = set(), set(), set(), {}, set()
        for _rel, kind, text in iter_texts(root):
            names = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text))
            names.update(re.findall(r"[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+", text))
            if kind == "changelog":      # history names things that no longer exist
                self.old |= names
            else:
                self.words |= names
            if kind in {"code", "tests", "config"}:
                self.code |= names
            for f in re.findall(r"(?<![\w-])--[A-Za-z][\w-]*", text):
                self.flags.setdefault(f.rstrip("-"), set()).add(kind)
            self.urls.update(u.rstrip(".,;:)]}>'\"*`") for u in re.findall(r"https?://[^\s<>\"'`)\]]+", text))
        self.files = {f.as_posix() for f in repo_files(root, include_skipped=True)}
        for f in self.files:
            self.words.update(re.findall(r"[A-Za-z_][\w-]*", f))

    def prose_only(self, name: str) -> bool:
        """True for a name that the documentation mentions but no code contains."""
        return len(self.code) > 500 and name in self.words and name not in self.code

    def flag(self, flag: str):
        """Return 'exact', 'old' (changelog only), 'word' or None."""
        kinds = self.flags.get(flag)
        if kinds:
            return "old" if kinds <= {"changelog"} else "exact"
        bare = flag.lstrip("-")
        options = {bare, bare.replace("-", "_")}
        if bare.startswith("no-"):
            if "--" + bare[3:] in self.flags:
                return "exact"
            options |= {bare[3:], bare[3:].replace("-", "_")}
        return "word" if options & self.words else None


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []
        self.claims = self.proven = 0
        self.area = "format"
        self.sections = {k: dict(checked=0, skipped=0, failed=0, warnings=0)
                         for k in ("format", "safety", "names", "signatures", "behavior", "runtime")}

    def count(self, key, skipped=False):
        self.sections[key]["skipped" if skipped else "checked"] += 1

    def coverage(self):
        result = {}
        for key, values in self.sections.items():
            done = values["checked"]
            total = done + values["skipped"]
            result[key] = dict(values, percent=round(done * 100 / total, 1) if total else None)
        return result

    def add(self, level: str, where: str, message: str):
        item = {"at": where, "message": message}
        bucket = self.errors if level == "error" else self.warnings
        if item not in bucket:
            bucket.append(item)
            self.sections[self.area]["failed" if level == "error" else "warnings"] += 1

    def claim(self, ok, where: str, message: str, level: str = "error"):
        self.area = "signatures" if message.startswith("signature ") else "names"
        self.count(self.area)
        self.claims += 1
        if ok:
            self.proven += 1
        else:
            self.add(level, where, message)

    def claim_name(self, corpus, name: str, where: str, shown: str, level: str = "error"):
        """Claim a method or argument: it should occur in code, not just in prose."""
        if name in getattr(corpus, "allowed", ()):
            self.count("names", True)
            return
        if name in corpus.old and name not in corpus.words:
            self.claim(False, where, f"{shown}: `{name}` appears only in the changelog; it may be gone", "warning")
        elif corpus.prose_only(name):
            self.claim(False, where, f"{shown}: `{name}` is in the documentation but not in the code; "
                                     "it may have been removed", "warning")
        else:
            self.claim(name in corpus.words, where, f"{shown}: `{name}` is not in the repository", level)


# --- form ------------------------------------------------------------------

def check_form(skill: Path, rep: Report, generated: bool = False):
    """Validate against the Agent Skills format and both agents' habits."""
    text = read_text(skill / "SKILL.md")
    if text is None:
        rep.add("error", "SKILL.md", "missing or unreadable")
        return None
    block, body, _ = split_frontmatter(text)
    if block is None:
        rep.add("error", "SKILL.md:1", "must start with YAML frontmatter between --- lines")
        return None
    fm, problems = parse_frontmatter(block)
    for p in problems:
        rep.add("error", "SKILL.md frontmatter", p)
    name, desc = fm.get("name"), fm.get("description")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64:
        rep.add("error", "name", "must be 1-64 lowercase letters, digits and single hyphens")
    else:
        if name != skill.resolve().name:
            rep.add("error", "name", f"{name!r} must equal the folder name {skill.resolve().name!r}")
        if re.search(r"claude|anthropic", name):
            rep.add("error", "name", "the Claude apps reject names with 'claude' or 'anthropic'")
        if name in {"helper", "utils", "tool", "tools", "skill", "library", "docs", "api"}:
            rep.add("warning", "name", "too vague; recent Codex versions list skills by name alone")
    if not isinstance(desc, str) or not desc.strip():
        rep.add("error", "description", "required")
    else:
        if len(desc) > 1024:
            rep.add("error", "description", f"{len(desc)} characters; the limit is 1024")
        if len(desc) < 80:
            rep.add("warning", "description", "very short; say what it does and when to use it")
        if re.search(r"[<>]", desc):
            rep.add("error", "description", "the Claude apps reject angle brackets here")
        if not re.search(r"\b(when|whenever|if the user|for (any|tasks))\b", desc, re.I):
            rep.add("warning", "description", "does not say when to use the skill")
    for key in sorted(set(fm) - SPEC_FIELDS):
        rep.add("warning", "SKILL.md frontmatter", f"`{key}` is not in the shared format; one agent may ignore it")
    if len(str(fm.get("compatibility") or "")) > 500:
        rep.add("error", "compatibility", "longer than 500 characters")
    meta = fm.get("metadata") if isinstance(fm.get("metadata"), dict) else {}
    if generated and not (meta.get("source") and meta.get("commit")):
        rep.add("warning", "metadata", "no source and commit, so updates cannot be detected")
    lines = body.count("\n") + 1
    if lines > 500:
        rep.add("error", "SKILL.md", f"{lines} lines; keep it under 500 and move detail to references/")
    if len(body) / 4 > 5000:
        rep.add("warning", "SKILL.md", f"about {len(body) // 4} tokens; aim for under 5000")
    if len(body.split()) < 60:
        rep.add("warning", "SKILL.md", "almost empty")
    return fm


def skill_docs(skill: Path) -> list:
    return [(f.as_posix(), read_text(skill / f) or "") for f in repo_files(skill, include_skipped=True)
            if f.suffix.lower() in {".md", ".txt"}]


def check_content(skill: Path, rep: Report):
    skill = skill.resolve()
    linked = set()
    for p in skill.rglob("*"):
        if p.is_symlink():
            rep.add("error", p.relative_to(skill).as_posix(), "symbolic links are not portable")
    for rel in repo_files(skill, include_skipped=True):
        text = read_text(skill / rel)
        if text is None:
            continue
        path = rel.as_posix()
        prose = rel.suffix.lower() in {".md", ".txt", ".yaml", ".yml"}
        for n, line in enumerate(text.splitlines(), 1):
            at = f"{path}:{n}"
            if INVISIBLE.search(line):
                rep.add("error", at, "invisible or bidirectional characters")
            if SECRET.search(line):
                rep.add("error", at, "looks like a real credential")
            if not prose:
                continue
            if PLACEHOLDER.search(line):
                rep.add("error", at, f"placeholder left in: {line.strip()[:70]}")
            for pat, why in DANGER:
                if pat.search(line):
                    rep.add("warning", at, f"{why}; keep it only if it is needed and explained")
            if re.search(r"(/Users/|/home/)[a-z][\w.-]*/|[A-Z]:\\Users\\|/tmp/skillveriq-", line):
                rep.add("error", at, "absolute path from one machine")
            if path == "SKILL.md" and re.search(r"\$\{CLAUDE_\w+\}|\$ARGUMENTS\b|(^|\s)!`", line):
                rep.add("warning", at, "Claude Code substitution; Codex will not expand it")
        if rel.suffix.lower() == ".md":
            bare = re.sub(r"```.*?```", "", text, flags=re.S)
            for target in re.findall(r"\]\(([^)\s]+)\)", bare):
                if re.match(r"[a-z][a-z0-9+.-]*:|#", target, re.I):
                    continue
                dest = ((skill / rel).parent / target.split("#")[0]).resolve()
                if skill != dest and skill not in dest.parents:
                    rep.add("error", path, f"link leaves the skill: {target}")
                elif not dest.exists():
                    rep.add("error", path, f"broken link: {target}")
            for target in re.findall(r"\b((?:references|scripts|assets)/[\w./-]*\w)", text):
                linked.add(target)
                if path == "SKILL.md" and not (skill / target).exists():
                    rep.add("error", path, f"mentions a missing file: {target}")
    for rel in repo_files(skill, include_skipped=True):
        path = rel.as_posix()
        if path.startswith("references/") and path not in linked:
            rep.add("warning", path, "never mentioned, so the agent will not open it")


# --- grounding -------------------------------------------------------------

def blocks(text: str):
    """Yield (language, first line number, code) for fenced blocks, then inline code."""
    lang, start, buf, fence = None, 0, [], ""
    for n, line in enumerate(text.splitlines(), 1):
        m = re.match(r"\s*(`{3,}|~{3,})\s*([\w+-]*)", line)
        if fence:
            if m and m.group(1).startswith(fence) and not m.group(2):
                yield lang, start, "\n".join(buf)
                fence = ""
            else:
                buf.append(line)
        elif m:
            fence, lang, start, buf = m.group(1), m.group(2).lower(), n + 1, []
        else:
            for c in re.findall(r"(?<!`)`([^`\n]+)`(?!`)", line):
                yield "inline", n, c


def commands(code: str):
    """Yield (line offset, words) for each simple command, with prompts removed."""
    joined = re.sub(r"\\\n\s*", lambda m: " \x00", code)
    offset = 0
    for line in joined.split("\n"):
        here = offset
        offset += 1 + line.count("\x00")
        line = re.sub(r"^\s*[$>%]\s+", "", line.replace("\x00", "")).strip()
        if not line or line.startswith("#"):
            continue
        try:
            lex = shlex.shlex(line, posix=True, punctuation_chars="|&;()<>")
            lex.whitespace_split = True
            words = list(lex)
        except ValueError:
            words = line.split()
        part: list = []
        for word in words + [";"]:
            if re.fullmatch(r"[|&;()]+", word):
                if part:
                    yield here, part
                part = []
            else:
                part.append(word)


def program(words: list):
    """Strip VAR=x, runners and `python -m`. Return (program, arguments)."""
    words = list(words)
    while words:
        head = words[0]
        if re.match(r"[A-Za-z_]\w*=", head) or head in RUNNERS:
            words.pop(0)
            while words and head in RUNNERS and words[0].startswith("-"):
                words.pop(0)
        elif head in {"uv", "poetry", "pipx", "bundle"} and words[1:2] in (["run"], ["exec"]):
            words = words[2:]
        elif head in {"python", "python3", "py"} and words[1:2] == ["-m"]:
            words = words[2:]
        else:
            break
    if not words:
        return None, []
    return re.sub(r"@[\w.^~-]+$", "", words[0]).rsplit("/", 1)[-1], words[1:]


def check_shell(code, at, corpus, own, rep, inline=False):
    for pat, _ in INSTALL:
        for m in pat.finditer(code):
            for word in re.split(r"\s*(?:&&|\|\||[;|#\n])", m.group(1))[0].split():
                word = word.strip("\"'")
                if word.startswith(("-", ".", "/", "$", "<", "git+")) or "://" in word or not word:
                    continue
                bare = re.split(r"\[|[=<>~!]=|(?<=.)@", word)[0]
                leaf = [w for w in re.split(r"[/@]", bare) if w]
                ok = all(w in corpus.words or w.replace("-", "_") in corpus.words or
                         re.sub(r"\W", "", w).isdigit() or "." in w for w in leaf)
                rep.claim(ok, at(0), f"package `{bare}` is never mentioned in the repository (possible wrong name)")
    for offset, words in commands(code):
        prog, args = program(words)
        if not prog or (prog in FOREIGN and prog not in own):
            continue
        if inline and prog not in own and not prog.startswith("-"):
            continue
        if prog.startswith("-"):
            args = words
        elif re.fullmatch(r"[A-Za-z][\w.-]*", prog):
            rep.claim(prog in corpus.words or prog in own, at(offset),
                      f"command `{prog}` is not in the repository", "warning")
            sub = args[0] if args else ""
            if prog in own and re.fullmatch(r"[a-z][a-z0-9_-]+", sub):
                rep.claim(sub in corpus.words, at(offset), f"subcommand `{prog} {sub}` is not in the repository")
        for arg in args:
            m = re.match(r"(--[A-Za-z][\w-]*)", arg)
            if m:
                check_flag(m.group(1), at(offset), corpus, rep)
            elif prog in own and re.fullmatch(r"-[a-z][a-z-]{2,}\w", arg):
                rep.claim(arg[1:] in corpus.words or len(set(arg[1:])) <= 4, at(offset),
                          f"option `{arg}` is not in the repository", "warning")


def check_flag(flag, where, corpus, rep):
    if flag in {"--help", "--version"}:
        return
    found = corpus.flag(flag)
    if found == "old":
        rep.claim(False, where, f"flag `{flag}` appears only in the changelog; it may be gone", "warning")
    elif found == "word":
        rep.claim(True, where, "")
    else:
        rep.claim(found, where, f"flag `{flag}` is not in the repository")


def check_python(code, at, corpus, rep):
    src = re.sub(r"^(>>>|\.\.\.) ?", "", code, flags=re.M)
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        if ">>>" not in code:
            rep.add("warning", at(0), "this Python block does not parse")
        return
    other, local = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mod = node.module if isinstance(node, ast.ImportFrom) else None
            for a in node.names:
                full = mod or a.name
                top = full.split(".")[0]
                ours = any(f"{top}/__init__.py" in f or f.endswith(f"{top}.py") for f in corpus.files)
                if not ours:
                    other.add((a.asname or a.name).split(".")[0])
                    continue
                parts = full.split(".") + ([a.name] if mod and a.name != "*" else [])
                missing = [p for p in parts if p not in corpus.words]
                rep.claim(not missing, at(node.lineno - 1),
                          f"import `{'.'.join(parts)}`: {', '.join(missing)} not in the repository")
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            local.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
            local.add(node.name)
            local |= {a.arg for a in ast.walk(node) if isinstance(a, ast.arg)}

    def root(node):
        while isinstance(node, (ast.Attribute, ast.Call, ast.Subscript)):
            node = node.func if isinstance(node, ast.Call) else node.value
        return node.id if isinstance(node, ast.Name) else None

    from .resolve import resolve
    handled = resolve(tree, at, corpus, rep, other)
    called = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    for node in ast.walk(tree):
        if id(node) in handled:
            continue
        if isinstance(node, ast.Attribute) and root(node) not in other and node.attr not in PY_BUILTIN | local:
            if id(node) in called:
                rep.claim_name(corpus, node.attr, at(node.lineno - 1), "method")
            else:                        # may be a field of the user's own data
                rep.claim(node.attr in corpus.words, at(node.lineno - 1),
                          f"`.{node.attr}` is not in the repository", "warning")
        elif isinstance(node, ast.Call) and root(node) not in other | PY_BUILTIN | local:
            for k in node.keywords:
                if k.arg:
                    rep.claim_name(corpus, k.arg, at(node.lineno - 1), f"argument `{k.arg}=`")


def check_other(code, lang, at, corpus, rep):
    for n, line in enumerate(code.split("\n")):
        line = re.sub(r"(^|\s)(//|#).*", "", line)
        for name in re.findall(r"\.([A-Za-z_]\w{3,})\s*\(", line):
            if name not in JS_COMMON:
                rep.claim(name in corpus.words, at(n), f"`.{name}()` is not in the repository", "warning")
        if lang in {"js", "javascript", "ts", "typescript", "jsx", "tsx"}:
            m = re.search(r"import\s+(?:type\s+)?\{([^}]*)\}\s+from\s+['\"]([^'\"]+)", line)
            if m and m.group(2).split("/")[-1] in corpus.words and not m.group(2).startswith("node:"):
                for name in re.findall(r"([A-Za-z_$][\w$]*)(?:\s+as\s+\w+)?\s*(?:,|$)", m.group(1)):
                    rep.claim(name in corpus.words, at(n), f"import `{name}` is not in the repository")


def check_config(code, at, corpus, rep):
    for n, line in enumerate(code.split("\n")):
        m = re.match(r"""\s*(?:-\s+)?["']?([A-Za-z][\w-]{3,})["']?\s*[:=](\s|$)""", line)
        if m:
            key = m.group(1)
            rep.claim(key in corpus.words or key.replace("-", "_") in corpus.words, at(n),
                      f"config key `{key}` is not in the repository", "warning")


def check_grounding(skill: Path, root: Path, rep: Report, own: set, source: str = "", allow=(), api=()):
    corpus = Corpus(root)
    corpus.api = api
    corpus.allowed = set(allow)
    corpus.words |= set(allow)
    corpus.code |= set(allow)
    for item in allow:
        if item.startswith("-"):
            corpus.flags[item] = {"code"}
        if "://" in item:
            corpus.urls.add(item)
    for path, text in skill_docs(skill):
        _, body, skipped = split_frontmatter(text)
        for lang, start, code in blocks(body):
            def at(offset, base=start):
                return f"{path}:{skipped + base + offset}"
            if lang == "inline":
                if re.match(r"--[A-Za-z][\w-]*([ =].*)?$", code):
                    check_flag(re.match(r"--[\w-]+", code).group(0), at(0), corpus, rep)
                elif re.fullmatch(r"[A-Z][A-Z0-9]*(_[A-Z0-9]+)+", code):
                    rep.claim(code in corpus.words, at(0), f"`{code}` is not in the repository", "warning")
                elif re.fullmatch(r"[A-Za-z_][\w.]*\(.*\)", code):
                    if code.split(".")[0] in STDLIB:
                        continue
                    if re.fullmatch(r"[A-Za-z_]\w*\(\s*\d+(?:\s*,\s*\d+)*\s*\)", code):
                        check_python(code, at, corpus, rep)
                    chain = code.split("(")[0].split(".")
                    for part in chain[1:] or chain:      # the first link is usually a variable
                        if part not in PY_BUILTIN and part not in JS_COMMON and len(part) > 2:
                            rep.claim_name(corpus, part, at(0), f"`{code}`")
                elif " " in code:
                    check_shell(code, at, corpus, own, rep, inline=True)
            elif lang in SHELL:
                check_shell(code, at, corpus, own, rep)
            elif lang in {"python", "py", "pycon"}:
                check_python(code, at, corpus, rep)
            elif lang in {"js", "javascript", "ts", "typescript", "jsx", "tsx", "go", "rust", "rs"}:
                check_other(code, lang, at, corpus, rep)
            elif lang in {"yaml", "yml", "toml", "json", "jsonc", "ini"}:
                check_config(code, at, corpus, rep)
        for m in re.finditer(r"https?://[^\s<>\"'`)\]]+", body):
            url = m.group(0).rstrip(".,;:*")
            if re.search(r"//(localhost|127\.|0\.0\.0\.0|\[::1|([\w-]+\.)*example\.(com|org|net))", url):
                continue
            base = url.split("#")[0].rstrip("/")
            ok = (source and url.startswith(source)) or \
                any(u.split("#")[0].rstrip("/") == base for u in corpus.urls)
            rep.claim(ok, f"{path}:{skipped + body.count(chr(10), 0, m.start()) + 1}",
                      f"link is not in the repository: {url}", "warning")


def check(skill: str, evidence=None, allow=()) -> Report:
    rep = Report()
    folder = Path(skill)
    rep.count("format")
    if check_form(folder, rep, bool(evidence)) is None:
        return rep
    rep.area = "safety"
    rep.count("safety")
    check_content(folder, rep)
    rep.area = "behavior"
    from .claims import verify
    verify(folder, evidence["source"] if evidence else None, rep)
    rep.area = "runtime"
    for lang, _, _ in blocks((folder / "SKILL.md").read_text(encoding="utf8")):
        if lang != "inline":
            rep.count("runtime", True)
    rep.area = "names"
    if evidence:
        own = {b for m in evidence["manifests"] for b in m["bins"]}
        for m in evidence["manifests"]:
            if m["name"]:
                own |= {m["name"], m["name"].rsplit("/", 1)[-1], m["name"].replace("-", "_")}
        own.add((evidence["source"]["source"] or "").rstrip("/").rsplit("/", 1)[-1])
        check_grounding(folder, Path(evidence["source"]["root"]), rep, own,
                        evidence["source"]["source"] or "", allow, evidence.get("api", []))
    return rep


def render(rep: Report, grounded: bool) -> str:
    out = []
    for label, items in (("ERROR", rep.errors), ("warning", rep.warnings)):
        out += [f"{label:7} {i['at']}: {i['message']}" for i in items]
    for area, stats in rep.coverage().items():
        pct = stats["percent"]
        out.append(f"{area}: {stats['checked']} checked, {stats['skipped']} skipped, "
                   + ("not assessed" if pct is None else f"{pct}% coverage")
                   + f", {stats['failed']} errors, {stats['warnings']} warnings")
    if grounded:
        out.append(f"grounding: {rep.proven} of {rep.claims} checkable claims found in the repository")
    out.append(f"{'FAILED' if rep.errors else 'PASSED'}: {len(rep.errors)} errors, {len(rep.warnings)} warnings")
    return "\n".join(out)
