# SkillVeriq Studio

Use a dedicated, trusted workspace. Studio resolves paths relative to the current directory and rejects paths outside it. Keep the program in a separate checkout when working on your own repositories.

## Local dashboard

Run `python skills/skillveriq/scripts/studio.py web` from the checkout. Open the printed URL on this computer. Stop with Ctrl+C. For a different workspace, run the same script by absolute path from there.

1. Enter a local source folder and a new lowercase skill name. Studio saves a reading guide and evidence in `drafts/NAME`.
2. Ask your coding agent to use SkillVeriq to complete the generated SKILL.md and agents/openai.yaml. The dashboard itself makes no model calls.
3. Audit the skill directory with the evidence directory. Read findings and try real examples in isolation. Only use evidence you generated yourself.
4. Install a reviewed skill into the current project. The dashboard refuses to overwrite changed versions. Use the CLI to back up or remove skills.

| Target | User directory under home | Project directory |
|---|---|---|
| claude | .claude/skills | .claude/skills |
| codex | .agents/skills | .agents/skills |
| cursor | .cursor/skills | .cursor/skills |
| gemini | .gemini/skills | .gemini/skills |
| antigravity | .gemini/antigravity/skills | .agents/skills |

The shared project directory appears once under Codex in inventory. Claude respects CLAUDE_CONFIG_DIR for user installs. Confirm discovery with your client.

## Audit and update

```sh
python skills/skillveriq/scripts/studio.py audit examples/artemis-android
python skills/skillveriq/scripts/studio.py audit drafts/demo/skill/demo drafts/demo
python skills/skillveriq/scripts/studio.py merge original edited upstream result
```

Any error sets the score to zero. Otherwise start at 60, subtract five per warning down to zero and add the rounded fraction of matched claims times 40. Without checkable evidence the maximum is 60. The optional scanner flags selected prompt injection, private keys and download-to-shell patterns in files up to 2 MB. Review scripts manually.

Keep a pristine original alongside your edited copy. Generate an incoming skill from the updated source. Merge the three into a fresh directory. Git handles concurrent line edits. A content conflict stops the operation before writing results. Review the diff and run audit with fresh evidence before installing.

## Optional MCP server

In a Python 3.12 virtual environment run `python -m pip install -r requirements-mcp.txt`. Point a stdio client at the environment interpreter and script. Example Codex configuration with paths to replace:

```toml
[mcp_servers.skillveriq]
command = "/absolute/path/to/venv/bin/python"
args = ["/absolute/path/to/skillveriq/skills/skillveriq/scripts/studio.py", "mcp"]
cwd = "/absolute/path/to/trusted-workspace"
```

On Windows select Scripts/python.exe and use forward slashes. The tools are inventory(), audit(skill, work) and draft(repo, name). Pass an empty work string for a format-only audit. Draft writes files locally. Keep installation under direct control.
