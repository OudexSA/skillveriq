# Claude Code and Codex

Both follow the open Agent Skills format (https://agentskills.io/specification), so one folder serves both. Checked against the official documentation in December 2026.

| | Claude Code | Codex |
| --- | --- | --- |
| User folder | `~/.claude/skills/NAME/` | `~/.agents/skills/NAME/` |
| Project folder | `.claude/skills/NAME/` | `.agents/skills/NAME/` |
| Call it by hand | `/NAME` | `$NAME`, or choose it under `/skills` |
| What it sees first | name and description | name and location; descriptions are left out by default since 0.176.0 |
| Extra file | none needed | `agents/openai.yaml`: display name, short description, default prompt |
| New skill not visible | `/reload-skills`, or restart | restart |

`CLAUDE_CONFIG_DIR` moves the Claude Code user folder, and `svq` respects it.

## Codex sandbox

In its default sandbox Codex may block network access and writing outside the project. `svq fetch` needs the network, and a user-level `svq install` writes to the home folder. Request approval for that command. If approval is not possible, ask the user to run it, or install with `--scope project`.

## Optional Codex settings

In `agents/openai.yaml`:

```yaml
interface:
  display_name: "Readable name"
  short_description: "One short line for the picker"
  default_prompt: "Use $skill-name to do a typical job"
policy:
  allow_implicit_invocation: true   # false: only when the user calls it
```

Set the policy to `false` for a skill whose use has side effects that the user should start on purpose, such as a deployment.

## Claude apps

Claude on the web, desktop and mobile takes a zip file that contains the skill folder: `svq package PATH`. Skills that rely on running scripts need code execution to be turned on there.

## Same skill in two places

Codex does not merge skills that share a name, so both can appear. Keep each skill at user level or at project level, not both.
