#!/bin/sh
# SessionStart check: Village's tools, dashboard and guard need Python 3.10+.
# Without it nothing of Village works, so say it once, plainly, instead of failing later.
CHECK='import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'
if python3 -c "$CHECK" >/dev/null 2>&1; then
  exit 0
fi
if python -c "$CHECK" >/dev/null 2>&1; then
  MSG='Village needs the python3 command: install Python 3.10+ so that python3 runs (on Windows, the python.org or Microsoft Store installer), then restart Claude Code.'
else
  MSG='Village needs Python 3.10+ and did not find it, so /village:explain, the dashboard and the read-only guard will not work. Install Python 3.10+ so that python3 runs, then restart Claude Code.'
fi
printf '{"systemMessage": "%s", "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "%s Tell the human this before starting any Village work."}}\n' "$MSG" "$MSG"
exit 0
