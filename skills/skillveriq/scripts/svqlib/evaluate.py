"""Run paired, text-only evaluations in separate temporary directories."""
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .common import SVQError


def trial(agent, prompt):
    exe = shutil.which(agent)
    if not exe:
        return {"status": "unavailable"}
    args = (["-p", "--tools", "", "--output-format", "json", "--no-session-persistence"]
            if agent == "claude" else
            ["exec", "--ignore-user-config", "--ignore-rules", "--ephemeral",
             "--skip-git-repo-check", "--sandbox", "read-only", "--json", "-"])
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            result = subprocess.run([exe, *args], input=prompt, capture_output=True,
                                    cwd=tmp, timeout=120, encoding="utf8", errors="replace")
            if result.returncode:
                return {"status": "cli_error", "code": result.returncode}
            if agent == "claude":
                obj = json.loads(result.stdout)
                if obj.get("is_error"):
                    return {"status": "cli_error"}
                answer, usage = obj["result"], obj.get("usage", {})
            else:
                events = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
                answer = [e["item"]["text"] for e in events if
                          e.get("type") == "item.completed" and e["item"]["type"] == "agent_message"][-1]
                usage = [e.get("usage", {}) for e in events if e.get("type") == "turn.completed"][-1]
            tokens = (sum(usage.get(k, 0) for k in ("input_tokens", "output_tokens",
                       "cache_creation_input_tokens", "cache_read_input_tokens")) if usage else None)
            return dict(status="ok", answer=answer, tokens=tokens, seconds=round(time.monotonic()-start, 3))
        except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, IndexError, TypeError):
            return {"status": "execution_error"}


def benchmark(agent, skill, tasks, repeats):
    if repeats < 3 or not tasks:
        raise SVQError("provide tasks and at least three repetitions")
    rows = []
    for task in tasks:
        pattern = re.compile(task["accept"], re.I)
        for i in range(repeats):
            for enabled in (bool(i % 2), not bool(i % 2)):
                prompt = "Answer in plain text only. Do not use tools or run code.\n"
                if enabled:
                    prompt += "Reference skill:\n" + skill + "\n"
                row = trial(agent, prompt + "Task: " + task["prompt"])
                if row["status"] == "ok":
                    row["passed"] = bool(pattern.fullmatch(row.pop("answer").strip()))
                rows.append(dict(row, task=task["id"], repeat=i+1, skill=enabled))
    summary = {}
    for enabled in (False, True):
        valid = [r for r in rows if r["skill"] == enabled and "passed" in r]
        count = len(valid)
        summary["with" if enabled else "without"] = dict(
            completed=count, planned=len(tasks)*repeats,
            success=sum(r["passed"] for r in valid)/count if count else None,
            seconds=round(sum(r["seconds"] for r in valid), 3) if count else None,
            tokens=sum(r["tokens"] for r in valid) if valid and all(r["tokens"] is not None for r in valid) else None)
    return dict(agent=agent, summary=summary, trials=rows)


def command(a):
    tasks = json.loads(Path(a.tasks).read_text(encoding="utf8"))
    skill = (Path(a.skill)/"SKILL.md").read_text(encoding="utf8")
    reports = [benchmark(agent, skill, tasks, a.repeats)
               for agent in (["claude", "codex"] if a.provider == "both" else [a.provider])]
    print(json.dumps(reports, indent=2))
    return int(any(r["status"] != "ok" for report in reports for r in report["trials"]))
