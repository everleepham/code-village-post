---
description: Show where the Village team is - current phase, step, open gate, agent states and recent activity - from .code-village/state.json.
disable-model-invocation: true
---

# /village:status

Read `.code-village/state.json` (schema: `${CLAUDE_PLUGIN_ROOT}/templates/state-schema.md`). If it does not exist, say "Village is not set up here. Next: /village:init" and stop.

First check that the safety guard can run: `python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"`. If that fails, start your reply with a warning in plain words: the guard and the dashboard are not running, so the rules against push, pull requests and writing outside the listed repos are not enforced, and installing Python 3.10+ as `python3` then restarting Claude Code fixes it.

Show, in English and compact:
1. Project, task, task branch, feature branch.
2. Phase and step `current/total`, as a one-line route: `✓ Context ✓ Interrogation ✓ Plan ✓ 1 ✓ 2 ⏸ 3 · 4 · 5 · 6 · Judging · Handover · Merge`.
3. The open gate, if any: kind, step, waiting since, and what the human can answer.
4. A table of agents: name, status, last note.
5. Approved steps: number, title, commit short shas, tests, review verdict.
6. Scores, if the Judging phase ran.
7. The last 5 log lines.

Keep it short: skip empty sections. End with the output of `python3 "${CLAUDE_PLUGIN_ROOT}/tools/next_steps.py" show` in a code block, so the human knows what to type next.

Do not change any file.
