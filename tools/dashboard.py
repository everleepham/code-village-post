#!/usr/bin/env python3
"""The dashboard link: starts the local hub if needed, registers this project, prints the private URL.

    dashboard.py [--dir ROOT] [--explain SLUG]

With --explain the link opens that explanation (its map, anatomy and simulation).
The link carries a per-user token: it works on this computer only; do not share it.
Standard library only. Exit 2 with a message when there is no Village here or the hub cannot start.
"""

from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server"))
import common  # noqa: E402


def find_root(start=None):
    current = os.path.realpath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    while True:
        if os.path.isfile(os.path.join(current, ".code-village", "project.json")):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            return None
        current = parent


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", default=None)
    parser.add_argument("--explain", default="", help="slug of an explanation to open")
    a = parser.parse_args(argv)
    if a.explain and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", a.explain):
        print("dashboard: --explain must be a slug (lowercase letters, digits and dashes)", file=sys.stderr)
        return 2
    root = find_root(a.dir)
    if not root:
        print("dashboard: Village is not set up here yet: /village:explain sets it up", file=sys.stderr)
        return 2
    if not common.ensure_hub():
        print(f"dashboard: the hub did not start; see {os.path.join(common.village_home(), 'hub.log')}", file=sys.stderr)
        return 2
    try:
        common.call("POST", "/api/projects/register", {"root": root})
    except Exception as exc:  # the hub answered health but not this: say so plainly
        print(f"dashboard: the hub refused this project: {exc}", file=sys.stderr)
        return 2
    print(common.dashboard_url(common.load_or_create_token(), root, explain=a.explain))
    if common.STALE_HUB:
        print(f"note: the dashboard is still served by Village {common.STALE_HUB[0]}; run  pkill -f \"village.*server/hub.py\"  "
              "and open the link again to get this version's dashboard", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
