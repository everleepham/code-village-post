#!/usr/bin/env python3
"""PreToolUse hook entry point for Village.

Reads the hook event from stdin and prints a permission decision as JSON when
a rule applies. Prints nothing (no opinion) outside Village projects.

This file must stay runnable on old Python 3 versions: if Python is older than
the guard needs, or the guard cannot load, it does not fail open. Inside a
Village project it asks the human before every command and file change.
"""

from __future__ import print_function  # so even Python 2 reaches the version check below

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MIN_PY = tuple(int(x) for x in os.environ.get("VILLAGE_GUARD_MIN_PY", "3.10").split("."))


def _in_village_project(event):
    start = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()
    current = os.path.realpath(start)
    while True:
        if os.path.isfile(os.path.join(current, ".code-village", "project.json")):
            return True
        parent = os.path.dirname(current)
        if parent == current:
            return False
        current = parent


def _ask_everything(event, why):
    """Fail closed but usable: the human approves each command and file change."""
    if not _in_village_project(event):
        return None
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": "Village safety guard is not running (" + why + "). Until it runs again, "
                                    "every command and file change needs your OK. Install Python 3.10+ as python3 "
                                    "and restart Claude Code.",
    }}


def main():
    raw = sys.stdin.read()
    try:
        event = json.loads(raw)
    except ValueError:
        return 0
    if sys.version_info[:len(MIN_PY)] < MIN_PY:
        result = _ask_everything(event, "Python %d.%d found, %s+ needed" % (sys.version_info[0], sys.version_info[1],
                                                                         ".".join(str(x) for x in MIN_PY)))
    else:
        try:
            sys.path.insert(0, HERE)
            from village_guard import evaluate, git_rules, decide
        except Exception as exc:  # a broken install must not switch the rules off
            result = _ask_everything(event, "it could not load: %s" % exc)
        else:
            try:
                result = evaluate(event, os.environ.get("CLAUDE_PROJECT_DIR"))
            except Exception as exc:  # never let a guard bug wedge the session, but stay safe
                command = ((event.get("tool_input") or {}).get("command")) or ""
                result = decide(git_rules.fallback(command), "ask") if command else None
                print("village guard error: %s" % exc, file=sys.stderr)
    if result:
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
