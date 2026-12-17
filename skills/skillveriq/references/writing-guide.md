# Writing guide

## Name

Recent Codex versions show skills by name alone until one is opened, so the name must say what the skill is for. Combine the tool with its job: `tinydb-json-database`, not `tinydb` or `db-helper`. Use at most 64 lowercase letters, digits and single hyphens. Avoid `claude` and `anthropic`, which the Claude apps reject.

## Description

Claude decides from the description whether to open the skill. Write it last, in this order:

1. What the agent can do with it, in concrete verbs.
2. `Use when ...`: situations, file types and words that users really type, including cases where they do not name the tool.
3. The near misses to leave alone, if a neighbour could be confused with it.

Put the important words first, because long lists get shortened. The limit is 1024 characters. Always quote the value, since an unquoted `: ` breaks the YAML.

Weak: `Helps with TinyDB.`

Strong: `Stores, queries and updates JSON documents in Python with TinyDB 4. Use when code imports tinydb, or when a small script needs a file-based document store without a server. Not for concurrent writers or large data.`

## What earns its place

Ask of every line: *would a strong model get this wrong without it?* Keep the line only if the answer is yes or probably.

| Keep | Cut |
| --- | --- |
| A default that loses data | What the project is and why it is great |
| An error message and its cause | Badges, history, credits, how to contribute |
| The argument that docs describe wrongly | Every flag, copied from `--help` |
| Old name to new name after a major version | General language or shell knowledge |
| Which of three options to choose | All three options with no opinion |
| A limit: size, concurrency, platform | "Be careful", "follow best practices" |

## How to phrase it

Give the action first, then the reason in a few words. A reason lets the agent handle cases that you did not foresee.

- Weak: `Make sure to handle the cache properly.`
- Strong: `Treat documents returned by search() as read-only. They are the cached objects, so changing one corrupts the next identical search.`

Show one complete example for each common job: real input, the command or code, and what comes back. Prefer an example that can be run as it stands.

Give the limits of what you know. If a statement comes from reading the code and was not run, and it matters, say so.

## Structure

```text
skill-name/
  SKILL.md            the common path; under 500 lines, ideally under 200
  agents/openai.yaml  how Codex shows it
  references/*.md     rare or long topics, one file per question a user might have
  scripts/*           only for code that must be exact each time
```

Link each reference from `SKILL.md` with a condition: "Read references/errors.md when a command fails." A bare list of links does not tell the agent when to open one. Keep references one level deep.

A good order for `SKILL.md`: what it is and the key decision; set-up check; the common jobs; pitfalls; version changes; where to read more.

## Portability

Claude Code and Codex share the format, not the extras. Stay with `name`, `description`, `license`, `compatibility` and `metadata`. Avoid `${CLAUDE_...}` variables, `$ARGUMENTS` and the `!` command prefix, which Codex does not expand. Refer to files relative to the skill's folder. Say "run" and "read the file" instead of naming one agent's tools.

## Final reading

- Could someone follow it without opening the repository?
- Is every behaviour claim tied to a line that you saw?
- Does it state the version it was written for?
- Is there anything that the agent would do correctly anyway? Cut it.
- Would any instruction surprise the user if they read it? Remove it or explain it.
