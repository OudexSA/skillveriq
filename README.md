![SkillVeriq](./assets/skillveriq.svg?v=2)

[![CI](https://github.com/OudexSA/skillveriq/actions/workflows/ci.yml/badge.svg)](https://github.com/OudexSA/skillveriq/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.9%2B-4455aa)
[![MIT](https://img.shields.io/badge/license-MIT-49bc9e)](LICENSE)
[![Version](https://img.shields.io/badge/version-1.1.0-5964d0)](CHANGELOG.md)

# SkillVeriq

**Turn repositories into agent skills and check the examples against source.** Built by [Soheyb Aouadi](https://github.com/OudexSA) · [العربية](README.ar.md)

### Quick start

With Git and Python 3.9+ in Bash or PowerShell 5.1+, from a directory without a skillveriq checkout, run this once. Substitute python3 where necessary.

```sh
git clone https://github.com/OudexSA/skillveriq.git
python skillveriq/install.py
```

The default installs for Claude Code and Codex. Select one target with `--agent cursor`, `--agent gemini`, `--agent antigravity`, `--agent claude` or `--agent codex`. Extra targets copy skill files to the corresponding discovery directories. Client versions may differ. See [Studio and MCP](STUDIO.md) for paths and setup.

### Command line

The core needs Python 3.9+ and Git only. Install directly from GitHub or use the checkout.

```sh
uvx --from git+https://github.com/OudexSA/skillveriq.git svq doctor
pipx install git+https://github.com/OudexSA/skillveriq.git
svq doctor
```

Inside the checkout, replace `svq` with `python skills/skillveriq/scripts/svq.py` if needed. Use `python install.py --agent claude --agent cursor` for two targets, or `--agent all` for every target. An explicit target replaces the default pair. Default uninstall warns about remaining copies.

For enhanced JS, TS, Go, Rust, Java, C# and PHP parsing, install `requirements-syntax.txt` in a separate Python 3.12 environment. Missing grammars fall back to the core scanner.

```sh
svq fetch msiemens/tinydb --ref 1e39ad3a2d9eca57efd9019fd089b5a04676da95 --out work
python -c "import shutil; shutil.copyfile('examples/tinydb-json-database/claims.json', 'work/claims.json')"
svq check examples/tinydb-json-database --work work --json
```

Keep behavioral citations in WORK/claims.json. Each entry specifies the exact claim, full commit, repository-relative file, one-based line and a short snippet. A matching location does not prove the whole sentence. Pitfalls without matching evidence are marked unverified. A skill may ship exceptions.json mapping historical names to reasons. Review exceptions before trusting results. Use `fetch --since OLD_SHA --skill PATH` to create api-changes.json with candidate line references. Runtime checks are reported separately by `svq run`.

### Local Studio

From the checkout run `python skills/skillveriq/scripts/studio.py web` and open the printed loopback URL. Create a draft from a local directory, complete it with your agent, audit it and install in the project. Try [Google ARTEMIS](examples/artemis-android/SKILL.md) as an example.

### Paired evaluation

Run `svq eval examples/tinydb-json-database examples/tinydb-json-database/tasks.json` with authenticated Claude and Codex CLIs. Review inputs before sending them to providers. Each task runs three times per condition in fresh directories. The treatment includes SKILL.md in the prompt. The grader matches the entire answer against a case-insensitive regular expression. Times and tokens are totals over completed trials. Missing results are excluded. These are narrow recall tests.

### Measured results

Codex CLI, 17 December 2026. One fixed question per project, three attempts per condition. Each cell contains correct answers, total reported tokens and total wall time. Claude CLI was unavailable. Blank provider runs are excluded.

| Task | Without skill | With skill |
|---|---|---|
| [artemis-android](examples/artemis-android/evaluation.json) | 0/3 · 43,202 · 98.47s | 3/3 · 43,677 · 87.59s |
| [pup-html-extraction](examples/pup-html-extraction/evaluation.json) | 3/3 · 38,975 · 69.31s | 3/3 · 46,577 · 90.38s |
| [tinydb-json-database](examples/tinydb-json-database/evaluation.json) | 3/3 · 43,131 · 93.60s | 3/3 · 46,984 · 91.80s |

The improvement was confined to the ARTEMIS tool name. These small recall tasks cannot establish general coding performance. The benchmark started at commit 4405201. No device actions were performed. [Separate offline container tests](https://github.com/OudexSA/skillveriq/actions/runs/50165641529) passed both TinyDB Python blocks and the pup shell block. The installation block was skipped.

The [pinned regression suite](https://github.com/OudexSA/skillveriq/actions/runs/50166184740) flagged all five deliberate mistakes. Unresolved dynamic calls count as warnings, so this metric includes uncertain results.

### Isolated examples

Review the package, pinned version and blocks first. Run `svq run examples/tinydb-json-database --package tinydb --approve` only with consent. The Docker build installs a pinned wheel or pup binary. Each executable block starts fresh without network, host mounts or root. Installation snippets are skipped. A venv isolates packages only and is not a security boundary.

### How it works


Give your coding agent a Git repository that has no `SKILL.md`. It reads the source, writes a skill, checks every flag and function in it against the code, tests it, and installs it in **Claude Code** and **Codex**.

[العربية](README.ar.md)

```text
You:   Make a skill from https://github.com/msiemens/tinydb and install it.
Agent: [fetches the release, reads docs and code, writes, checks, tests, installs]
```

## Why not just summarize the README?

Because the agent can already read a README. A useful skill holds what the agent would get *wrong*: defaults that lose data, interfaces that changed, places where the documentation and the code disagree. And it must not invent anything. So the work is split:

| Part | Done by |
| --- | --- |
| Download a pinned version; list entry points, flags, public API, environment variables, license and docs worth reading | script |
| Decide what matters, read the code, find the surprises, write | your agent, following the skill |
| Look up every flag, import, method, argument, package name and link in the repository | script |
| Try real tasks, check triggering, run the examples | your agent |
| Install for both agents with backups, detect updates, remove | script |

The checker flags unsupported interfaces. For example, it can report these findings.

```text
ERROR   SKILL.md:16: argument `autocommit=`: `autocommit` is not in the repository
ERROR   SKILL.md:18: method `TinyDB.find_one`: `find_one` is not in the repository
warning SKILL.md:17: method `TinyDB.purge`: `purge` is in the documentation but not in the code; it may have been removed
grounding: 5 of 15 checkable claims found in the repository
```

See [examples](examples/README.md) for three examples.

## Install

You need Python 3.9+ and git. Nothing else.

```bash
git clone https://github.com/OudexSA/skillveriq
cd skillveriq
python3 install.py            # both agents; or --agent claude, --agent codex
```

On Windows, use `python install.py`. To update, run `git pull` and then `python3 install.py --force`; the old copy is kept as a backup.

As a Claude Code plugin instead:

```bash
claude plugin marketplace add OudexSA/skillveriq
claude plugin install skillveriq@skillveriq
```

## Use

Ask in your own words, in any language:

- "Turn github.com/owner/tool into a skill and install it for Claude Code and Codex."
- "Make a skill for the package in this monorepo: https://github.com/owner/repo/tree/main/packages/x"
- "Are any of my generated skills out of date?"

Call it by name with `/skillveriq` in Claude Code (`/skillveriq:skillveriq` as a plugin) or `$skillveriq` in Codex.

The script also works alone. The alias below is for Bash. PowerShell users can use the installed svq command directly.

```bash
alias svq='python3 ~/.claude/skills/skillveriq/scripts/svq.py'
svq fetch owner/repo --ref release     # evidence.json and brief.md
svq check path/to/skill --work WORK    # format, safety and grounding; works on any skill
svq list --updates
svq uninstall NAME
svq package path/to/skill              # zip for the Claude apps
```

## Safety

- Repositories are treated as untrusted. Static analysis does not execute their code, git hooks are off, links are not followed, and text that tries to instruct an AI is reported instead of obeyed.
- Testing a tool means running it. The agent asks first and uses the published package in a dedicated container. A virtual environment alone is insufficient.
- Install never overwrites a different version without `--force`. Replaced and removed skills move to `~/.skillveriq/backups`.
- Read a generated skill before you trust it. Agents follow skills.

## Limits

- Static matches and citation checks show where evidence exists. They cannot prove every behavioral claim. Reading and testing cover that part, and they depend on your agent.
- Python supports argument binding. Optional syntax parsers extract declarations in seven additional languages. Dynamic dispatch can remain unresolved. A name found nowhere in the repository is an error, unless the class has a base outside it.
- Very large repositories are read up to 60 MB of text. Point it at a subfolder.
- A desktop program with only a graphical interface makes a poor skill.

## Develop

```bash
python3 -m unittest discover -s tests
```

The tests need no network. [MIT license](LICENSE).
