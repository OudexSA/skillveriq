# What to look for, by kind of project

The brief guesses the kind from signals in the files. Decide for yourself. Many projects are two kinds at once: choose the one that the user will use.

**Contents:** command-line tool, library, service or HTTP API, MCP server, framework or template, machine-learning model, infrastructure, knowledge base, application.

## Command-line tool

Read the argument parser, not only the README. Look for:

- Input and output: standard input, files, several files, exit codes, what "no match" looks like.
- Machine-readable output (`--json`, `--quiet`) and whether it is stable. Agents should prefer it.
- Prompts, pagers, colours and progress bars that hang or pollute a non-interactive run, and the flag that turns them off.
- Commands that overwrite or delete, and their dry-run option.
- Quoting: patterns or expressions that the shell would change.
- Flags that the parser accepts only in one form, such as `--file x` but not `--file=x`.

Structure: job, command, result. Follow with a short table of the flags that matter.

## Library

Read the package's public exports, then the classes behind them. Look for:

- The smallest complete program.
- Object lifetimes: what must be closed, awaited, flushed or shared.
- Thread, process and async rules.
- What raises, what returns `None`, and what fails silently.
- Mutable defaults, caches and shared state.
- Names that changed in the last major versions.

Structure: minimal program, common jobs as short snippets, pitfalls, old-to-new table.

## Service or HTTP API

Look for authentication, base URL, pagination, rate limits, retries and idempotency, error bodies, required environment variables, and local start-up with its health check. Take endpoints from the route definitions or the OpenAPI file. Separate "run the server" from "call the server"; they are often two skills. Never put a real key in an example.

## MCP server

The server gives the agent tools, so the skill should say how to connect it and when to use which tool. Look for the start command, transport, environment variables, and each tool's name, arguments, limits and side effects. Give the set-up for both agents: `claude mcp add` for Claude Code, and `codex mcp add` or `~/.codex/config.toml` for Codex. Check the current syntax with each program's `--help`.

## Framework or template

Look for the project layout, what is generated and must not be edited, the order of commands, conventions that the framework enforces, configuration precedence, and the upgrade path. The decisions matter most: where does this code belong?

## Machine-learning model

Look for hardware and memory needs, the exact input format (sampling rate, resolution, prompt template), precision and device settings, download size and location, the license of the *weights* as well as the code, and known failure cases. State the smallest configuration that works.

## Infrastructure

Look for required variables, state, permissions, what a change destroys, and how to preview it. Put the preview command before the apply command every time, and tell the agent to show the user the plan.

## Knowledge base

Curated lists, guides and standards have no interface. The value is in choosing and applying, so write the decision procedure: which questions to ask, which criteria to use, what to recommend. Do not copy the collection. Link to it, or bring a small index into `references/` if the license allows.

## Application

If people only click through a user interface, a skill helps little. Look for a command-line mode, an API, a file format or plug-in interface, and write about that. If there is none, tell the user that this repository is a poor fit and say what would work instead.

## When to make several skills

Split when two groups of users would never need each other's half, or when the description needs "and also". Do not split by folder. Three focused skills work better than one that covers a whole monorepo.
