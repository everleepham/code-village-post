#!/usr/bin/env python3
"""PreToolUse hook entry point for Code Village Post.

Reads the hook event from stdin and prints a permission decision as JSON when
a rule applies. Prints nothing (no opinion) outside Code Village projects.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from village_guard import evaluate, git_rules, decide  # noqa: E402


def main() -> int:
    raw = sys.stdin.read()
    try:
        event = json.loads(raw)
    except ValueError:
        return 0
    try:
        result = evaluate(event, os.environ.get("CLAUDE_PROJECT_DIR"))
    except Exception as exc:  # never let a guard bug wedge the session, but stay safe
        command = ((event.get("tool_input") or {}).get("command")) or ""
        result = decide(git_rules.fallback(command), "ask") if command else None
        print(f"village guard error: {exc}", file=sys.stderr)
    if result:
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
