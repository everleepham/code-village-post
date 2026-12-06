---
description: Show where the Code Village team is - current phase, step, open gate, agent states and recent activity - from .code-village/state.json.
disable-model-invocation: true
---

# /village:status

Read `.code-village/state.json` (schema: `${CLAUDE_PLUGIN_ROOT}/templates/state-schema.md`). If it does not exist, say "No post office here yet. Run /village:init." and stop.

Show, in English and compact:
1. Project, task, task branch, feature branch.
2. Phase and step `current/total`, as a one-line route: `✓ Context ✓ Interrogation ✓ Plan ✓ 1 ✓ 2 ⏸ 3 · 4 · 5 · 6 · Judging · Handover · Merge`.
3. The open gate, if any: kind, step, waiting since, and what the human can answer.
4. A table of agents: name, status, last note.
5. Approved steps: number, title, commit short shas, tests, review verdict.
6. Scores, if the Judging phase ran.
7. The last 5 log lines.

Do not change any file.
