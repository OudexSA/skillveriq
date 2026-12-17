# Testing a generated skill

Three levels. Do the first two every time, and the third when it is possible. Report which ones you did.

## 1. Tasks

Write three to five tasks in the words that a user would type, without naming the skill:

- one ordinary job,
- one that runs into a pitfall that the skill describes,
- one where an older version's interface is the tempting wrong answer, or where docs and code disagree.

For each, write down how to recognise a correct result *before* solving it: "prints a JSON array, even for one match" can be checked, "works well" cannot.

Solve each task with only the skill's text. If you must go back to the repository, add what was missing. If you did not use a section in any task, ask whether it should be there.

You wrote the skill, so you already know the answers. A fresh session is a fairer test. If the user wants that and accepts the extra usage, run the same task with and without the skill and compare:

```bash
claude -p "TASK"
codex exec "TASK"
```

If the answers are equally good without the skill, then the skill adds nothing for that task. Sharpen it or drop that part.

## 2. Triggering

Write five requests that should open the skill and five that should not. Good negatives are close: a competing tool, the same file type with a different job, a general question about the topic. "Write a poem" tests nothing.

Judge each one from the description alone, then from the name alone, since recent Codex versions list only names. Fix misses by adding the user's words. Fix false hits by narrowing the job or naming the exclusion.

## 3. Execution

Ask for explicit approval before running third-party examples. Use a disposable container with no host mounts or credentials. A venv alone is not a security boundary. For supported packages, review the recipe and use `svq run SKILL --package PACKAGE --approve`. The installation phase can access the network. Execution must have no network. Record skipped blocks honestly.

For paired evaluation, review the public text and task file first. Use `svq eval SKILL TASKS.json` with authenticated CLIs and compare completed trials only.

- Install the exact version that the skill is written for.
- Run every block in the skill as written.
- Provoke every pitfall and confirm the stated symptom.
- Use invented data, no credentials, and no production service.

If something behaves differently, correct the skill. If a permission rule blocks the run, stop there and report the skill as checked by reading only.

## Keep the cases

Save the tasks and expected results in `WORK/evals/`, outside the skill, so that they cost no context. Reuse them after each update.
