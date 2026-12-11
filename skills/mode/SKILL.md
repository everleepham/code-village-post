---
description: Change how Village works in this project - write code + explain, write code fast, or explain only - and show the next command.
argument-hint: "[learn | fast | explain]"
disable-model-invocation: true
---

# /village:mode — how Village works here

`NEXT="${CLAUDE_PLUGIN_ROOT}/tools/next_steps.py"`. Be short.

1. If `.code-village/project.json` is missing: say "Village is not set up here: run /village:init." and stop.
2. If `state.json` has `"active": true`, say in one line that a task is running and the new way of working applies from the next task; go on.
3. The choice: `$ARGUMENTS` if it names one (`learn`, `fast`, `explain`, or words like "explain only", "fast"); otherwise ask with the AskUserQuestion tool, the current one marked (first line of `python3 "$NEXT" show`):
   - **Write code + explain** (`learn`): Village builds in small steps, explains each one, and you approve every step.
   - **Write code fast** (`fast`): you approve the plan and the merge; the steps in between run without stopping.
   - **Explain only** (`explain`): Village never changes code; it explains parts, people's changes and flows.
4. Switching to `learn` or `fast` when no repo has `"access": "write"`: ask which repo(s) Village may change (this one by default) and pass each with `--write <repo name>`.
5. Run `python3 "$NEXT" set-style <choice> [--write <repo> ...]`. Switching to a writing way also needs `.code-village/rules.md`, `lessons.md` and `qa-log.md`: create the missing ones as `/village:init` does, quietly.
6. Your whole reply: "Village now works as: <name>." and the tool's output in a code block, unchanged.
