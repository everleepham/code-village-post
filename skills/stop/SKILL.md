---
description: Pause or abandon the current Code Village run. Keeps every record, branch and commit, closes the open gate, and lets the main session edit code again. Resume later with /village:start --resume.
argument-hint: "[reason]"
disable-model-invocation: true
---

# /village:stop

1. Read `.code-village/state.json`. If there is no active run, say so and stop.
2. If `state.gate.id` is set and the `gate_close` tool is available, call it with `decision: "stop"` and `text`: `$ARGUMENTS` (or "paused by the human").
3. Update `state.json`: `active: false`, `gate.open: false`, keep `phase` and `step` as they are, add a log line `{"agent": "postmaster", "msg": "run paused: <reason>"}`.
4. Append to `.code-village/decisions.md`: time, "stop", the reason.
5. Do not touch git: no reset, no branch deletion, no revert. Report in 3 lines: where the run stopped (phase, step, task branch `agent/<task>`), that the main session may edit code again, and that `/village:start --resume` continues from the same place.
