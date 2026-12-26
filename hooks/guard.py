#!/usr/bin/env python3
"""PreToolUse hook entry point for Village.

Reads the hook event from stdin and prints a permission decision as JSON when
a session that is explaining tries to change the code. Prints nothing (no
opinion) otherwise, and always outside Village projects.

This file must stay runnable on old Python versions: if Python is older than
the guard needs, or the guard cannot load, it says nothing and exits 0. The
start-of-session check tells the human what is missing.
"""

from __future__ import print_function  # so even Python 2 reaches the version check below

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MIN_PY = tuple(int(x) for x in os.environ.get("VILLAGE_GUARD_MIN_PY", "3.10").split("."))


def _read_event():
    """The hook event, whatever the terminal's encoding: bytes decoded as UTF-8."""
    stream = getattr(sys.stdin, "buffer", sys.stdin)
    raw = stream.read()
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "replace")
    return json.loads(raw)


def main():
    try:
        event = _read_event()
    except (ValueError, OSError):
        return 0
    if not isinstance(event, dict):
        return 0
    if sys.version_info[:len(MIN_PY)] < MIN_PY:
        return 0  # too old to run the guard: the start-of-session check already told the human
    try:
        sys.path.insert(0, HERE)
        from village_guard import evaluate
        result = evaluate(event, os.environ.get("CLAUDE_PROJECT_DIR"))
    except Exception as exc:  # a guard bug must never wedge the session
        result = None
        print("village guard error: %s" % exc, file=sys.stderr)
    if result:
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    # Exit 2 would make Claude Code block the command, and any other code shows "hook failed":
    # whatever happens, answer with JSON (or nothing) and exit 0.
    try:
        main()
    except BaseException as exc:  # noqa: B902 - even KeyboardInterrupt or a broken pipe
        try:
            print("village guard error: %r" % (exc,), file=sys.stderr)
        except Exception:
            pass
    sys.exit(0)
