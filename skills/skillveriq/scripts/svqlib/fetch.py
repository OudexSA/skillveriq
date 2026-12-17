"""Get a pinned, inert copy of a repository into a fresh work folder."""
from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .common import SVQError, git

SAFE_REF = re.compile(r"(?!-)(?!.*\.\.)[\w./+@-]+$")


def parse_source(source: str) -> dict:
    """Turn owner/repo, a web link, an SSH address or a local path into parts."""
    source = source.strip()
    if not source or source.startswith("-"):
        raise SVQError(f"not a repository: {source!r}")
    if re.fullmatch(r"[\w.-]+/[\w.-]+", source) and not Path(source).exists():
        return {"url": f"https://github.com/{source.removesuffix('.git')}", "tail": []}
    if re.fullmatch(r"git@[\w.-]+:[\w./~-]+", source):
        return {"url": source, "tail": []}
    if source.startswith(("https://", "ssh://")):
        u = urlsplit(source)
        if u.password or (u.scheme == "https" and u.username):
            raise SVQError("remove the credentials from the URL; use a git credential helper")
        if u.scheme == "ssh":
            return {"url": source, "tail": []}
        parts = [unquote(p) for p in u.path.split("/") if p]
        tail = []
        for marker in ("tree", "blob"):
            if marker in parts[2:]:
                at = parts.index(marker, 2)
                tail = parts[at + 1:]
                if marker == "blob":
                    tail = tail[:-1]
                parts = parts[:at]
                break
        if parts and parts[-1] == "-":       # GitLab: /group/project/-/tree/...
            parts = parts[:-1]
        if u.hostname in {"github.com", "www.github.com"}:
            parts = parts[:2]                # drop /issues, /releases and the like
        if len(parts) < 2:
            raise SVQError(f"the link does not name a repository: {source}")
        host = u.netloc.removeprefix("www.")
        return {"url": f"https://{host}/" + "/".join(parts).removesuffix(".git"), "tail": tail}
    if Path(source).is_dir():
        return {"path": Path(source).resolve(), "tail": []}
    raise SVQError(f"unsupported source: {source!r} (use owner/repo, an https link, "
                   "git@host:path, or a local folder)")


def remote_refs(url: str) -> dict:
    refs = {}
    for line in git(["ls-remote", "--symref", "--", url], timeout=60).splitlines():
        left, _, name = line.partition("\t")
        if left.startswith("ref: "):
            refs["@default"] = left[5:].removeprefix("refs/heads/")
        elif name:
            refs[name] = left
    return refs


def latest_tag(refs: dict):
    """The highest stable version tag, or None."""
    best = None
    for name in refs:
        m = re.fullmatch(r"refs/tags/(.*?v?(\d+)\.(\d+)(?:\.(\d+))?)", name)
        if m and not re.search(r"[/@]", m.group(1)):
            key = tuple(int(x or 0) for x in m.groups()[1:])
            if best is None or key > best[0]:
                best = (key, m.group(1))
    return best[1] if best else None


def split_tail(tail: list, refs: dict):
    """Split branch/with/slash/sub/folder using the branches that exist."""
    for n in range(len(tail), 0, -1):
        name = "/".join(tail[:n])
        if f"refs/heads/{name}" in refs or f"refs/tags/{name}" in refs:
            return name, "/".join(tail[n:])
    return (tail[0], "/".join(tail[1:])) if tail else (None, "")


def fetch(source: str, ref: str | None = None, subdir: str = "", out: str | None = None,
          since: str | None = None) -> dict:
    parsed = parse_source(source)
    for label, value in (("ref", ref), ("since", since)):
        if value and not SAFE_REF.match(value):
            raise SVQError(f"unsafe {label}: {value!r}")
    if out:
        work = Path(out).resolve()
        if work.exists() and any(work.iterdir()):
            raise SVQError(f"{work} is not empty; choose a new folder")
        work.mkdir(parents=True, exist_ok=True)
    else:
        work = Path(tempfile.mkdtemp(prefix="skillveriq-")).resolve()

    info = {"work": str(work), "ref": ref, "subdir": subdir}
    if "path" in parsed:
        repo = parsed["path"]
        try:
            commit = git(["rev-parse", "HEAD"], cwd=repo).strip()
        except SVQError:
            commit = None
        info.update(source=str(repo), commit=commit, latest_tag=None, local=True)
    else:
        url = parsed["url"]
        refs = remote_refs(url)
        if parsed["tail"]:
            tail_ref, tail_sub = split_tail(parsed["tail"], refs)
            ref, subdir = ref or tail_ref, subdir or tail_sub
        newest = latest_tag(refs)
        if ref == "release":
            if not newest:
                raise SVQError("this repository has no stable version tag; omit --ref")
            ref = newest
        repo = work / "repo"
        repo.mkdir()
        git(["init", "-q"], cwd=repo)
        git(["remote", "add", "origin", url], cwd=repo)
        git(["fetch", "-q", "--depth", "1", "--no-tags", "origin", ref or "HEAD"],
            cwd=repo, timeout=900)
        git(["checkout", "-q", "--detach", "FETCH_HEAD"], cwd=repo, timeout=300)
        info.update(source=url, ref=ref or refs.get("@default"), subdir=subdir, local=False,
                    commit=git(["rev-parse", "HEAD"], cwd=repo).strip(),
                    latest_tag=newest)
        tagged = refs.get(f"refs/tags/{newest}^{{}}") or refs.get(f"refs/tags/{newest}")
        info["is_release"] = bool(newest) and tagged == info["commit"]
        if since:
            git(["fetch", "-q", "--depth", "1", "--no-tags", "origin", since],
                cwd=repo, timeout=900)
            info["previous"] = git(["rev-parse", "FETCH_HEAD"], cwd=repo).strip()
            diff = git(["diff", "--no-ext-diff", "--no-textconv", "--stat=160",
                        "--summary", info["previous"], "HEAD", "--", subdir or "."], cwd=repo)
            (work / "changes.txt").write_text(diff or "no changes\n", encoding="utf-8")
            info["changes"] = str(work / "changes.txt")

    root = (Path(repo) / subdir).resolve()
    if root != Path(repo).resolve() and Path(repo).resolve() not in root.parents:
        raise SVQError("subdir leaves the repository")
    if not root.is_dir():
        raise SVQError(f"no such folder in the repository: {subdir}")
    info.update(repo=str(Path(repo).resolve()), root=str(root))
    (work / "source.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info


def load_source(work: str) -> dict:
    p = Path(work) / "source.json"
    if not p.is_file():
        raise SVQError(f"{work} is not a work folder (run `fetch` first)")
    return json.loads(p.read_text(encoding="utf-8"))
