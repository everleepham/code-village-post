---
description: Open the Village dashboard for this project - every explanation with its code map, anatomy and simulation. Starts the local hub if needed and prints the private link.
disable-model-invocation: true
---

# /village:dashboard

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/tools/dashboard.py"`.
   - It prints the link: show "Your dashboard: <url>" and one line: the link carries a private token, so do not share it; it works only on this computer. If it prints a note under the link, pass it on.
   - "Village is not set up here yet": say "Explain something first: /village:explain <what>" and stop.
   - Any other error: show it, and point to `~/.code-village/hub.log`.
