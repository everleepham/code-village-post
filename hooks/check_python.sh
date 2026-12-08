#!/bin/sh
# SessionStart check: Village's safety guard and dashboard need Python 3.10+.
# A missing Python makes a hook error, and Claude Code does not block on hook errors,
# so the rules would be off without anyone noticing. Say it out loud instead.
CHECK='import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'
if python3 -c "$CHECK" >/dev/null 2>&1; then
  exit 0
fi
if python -c "$CHECK" >/dev/null 2>&1; then
  MSG='Village: the safety guard works, but the dashboard needs the python3 command. Install Python 3.10+ so that python3 runs (on Windows, the python.org or Microsoft Store installer), then restart Claude Code. Gates still work in the chat.'
else
  MSG='Village: Python 3.10+ was not found. Its safety guard cannot run, so the rules against push, pull requests and writing outside your repos are NOT enforced, and the dashboard is off. Install Python 3.10+ so that python3 runs, then restart Claude Code.'
fi
printf '{"systemMessage": "%s", "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "%s Tell the human this before starting any Village work."}}\n' "$MSG" "$MSG"
exit 0
