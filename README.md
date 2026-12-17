![SkillVeriq](assets/skillveriq.svg)

[![CI](https://github.com/soheyb-aouadi/skillveriq/actions/workflows/ci.yml/badge.svg)](https://github.com/soheyb-aouadi/skillveriq/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.9%2B-4455aa)
[![MIT](https://img.shields.io/badge/license-MIT-49bc9e)](LICENSE)
[![Version](https://img.shields.io/badge/version-1.0.0-5964d0)](CHANGELOG.md)

# SkillVeriq

**Turn repositories into agent skills and check the examples against source.** Built by [Soheyb Aouadi](https://github.com/soheyb-aouadi) · [العربية](README.ar.md)

### Quick start

With Git and Python 3.9+ in Bash or PowerShell 7, from a directory without a skillveriq checkout, run this once. Substitute python3 where necessary.

```sh
git clone https://github.com/soheyb-aouadi/skillveriq.git && python skillveriq/install.py
```

The default installs for Claude Code and Codex. Select one target with `--agent cursor`, `--agent gemini`, `--agent antigravity`, `--agent claude` or `--agent codex`. Extra targets copy skill files to the corresponding discovery directories. Client versions may differ. See [Studio and MCP](STUDIO.md) for paths and setup.

### Local Studio

From the checkout run `python skills/skillveriq/scripts/studio.py web` and open the printed loopback URL. Create a draft from a local directory, complete it with your agent, audit it and install in the project. Try [Google ARTEMIS](examples/artemis-android/SKILL.md) as an example.

### Paired evaluation

Run `svq eval examples/tinydb-json-database examples/tinydb-json-database/tasks.json` with authenticated Claude and Codex CLIs. Review inputs before sending them to providers. Each task runs three times per condition in fresh directories. The treatment includes SKILL.md in the prompt. The grader matches the entire answer against a case-insensitive regular expression. Times and tokens are totals over completed trials. Missing results are excluded. These are narrow recall tests.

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

The lookup is what stops invented interfaces:

```text
ERROR   SKILL.md:16: argument `autocommit=`: `autocommit` is not in the repository
ERROR   SKILL.md:18: method: `find_one` is not in the repository
warning SKILL.md:17: method: `purge` is in the documentation but not in the code; it may have been removed
grounding: 5 of 15 checkable claims found in the repository
```

See [examples](examples/README.md) for three examples.

## Install

You need Python 3.9+ and git. Nothing else.

```bash
git clone https://github.com/soheyb-aouadi/skillveriq
cd skillveriq
python3 install.py            # both agents; or --agent claude, --agent codex
```

On Windows, use `python install.py`. To update, run `git pull` and then `python3 install.py --force`; the old copy is kept as a backup.

As a Claude Code plugin instead:

```bash
claude plugin marketplace add soheyb-aouadi/skillveriq
claude plugin install skillveriq@skillveriq
```

## Use

Ask in your own words, in any language:

- "Turn github.com/owner/tool into a skill and install it for Claude Code and Codex."
- "Make a skill for the package in this monorepo: https://github.com/owner/repo/tree/main/packages/x"
- "Are any of my generated skills out of date?"

Call it by name with `/skillveriq` in Claude Code (`/skillveriq:skillveriq` as a plugin) or `$skillveriq` in Codex.

The script also works alone:

```bash
alias svq='python3 ~/.claude/skills/skillveriq/scripts/svq.py'
svq fetch owner/repo --ref release     # evidence.json and brief.md
svq check path/to/skill --work WORK    # format, safety and grounding; works on any skill
svq list --updates
svq uninstall NAME
svq package path/to/skill              # zip for the Claude apps
```

## Safety

- Repositories are treated as untrusted. Their code is never run by the scripts, git hooks are off, links are not followed, and text that tries to instruct an AI is reported instead of obeyed.
- Testing a tool means running it. The agent is told to ask first, and to use the published package in an isolated environment.
- Install never overwrites a different version without `--force`. Replaced and removed skills move to `~/.skillveriq/backups`.
- Read a generated skill before you trust it. Agents follow skills.

## Limits

- The check proves that a name exists in the repository, not that a sentence about it is true. Reading and testing cover that part, and they depend on your agent.
- Signatures are extracted for Python, JavaScript, TypeScript, Go and Rust. Other languages still get the rest of the analysis and the lookup.
- Very large repositories are read up to 60 MB of text. Point it at a subfolder.
- A desktop program with only a graphical interface makes a poor skill.

## Develop

```bash
python3 -m unittest discover -s tests
```

The tests need no network. [MIT license](LICENSE).
