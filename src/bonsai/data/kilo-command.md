---
description: Do the next task of the Bonsai plan in .bonsai/
agent: bonsai-task
model: {{TASK_MODEL}}
subtask: true
---
Continue the durable plan in `.bonsai/`. Read `state.json`, `PLAN.md` and the last 20 lines of `JOURNAL.jsonl`.

Do exactly one task: the `in_progress` task, otherwise the first `pending` one. Follow your agent rules: checkpoint with `bonsai checkpoint` as you go, run the task's `verify` command, mark it done only when it passes, then stop.
