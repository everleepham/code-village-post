#!/usr/bin/env python3
"""Fail if any commit subject in a range breaks Conventional Commits: type(scope): summary.

    python .github/scripts/check_commits.py <base> <head> [default-branch]
A new branch has no base (all zeros): then only its commits not yet on origin/<default-branch> are checked.
Merge commits made by GitHub ("Merge pull request …") are skipped.
"""
import re
import subprocess
import sys

CONVENTIONAL = re.compile(
    r"^(feat|fix|chore|docs|refactor|test|perf|build|ci|style|revert)\([a-z0-9][a-z0-9._/-]*\)!?: \S.*$")


def main() -> int:
    base, head = sys.argv[1], sys.argv[2]
    default = sys.argv[3] if len(sys.argv) > 3 else "main"
    if set(base) <= {"0"}:
        known = subprocess.run(["git", "rev-parse", "--verify", "-q", f"origin/{default}"], capture_output=True).returncode == 0
        rng = f"origin/{default}..{head}" if known else head
    else:
        rng = f"{base}..{head}"
    log = subprocess.run(["git", "log", "--no-merges", "--format=%h %s", rng], capture_output=True, text=True, check=True).stdout
    bad = [line for line in log.splitlines() if not CONVENTIONAL.match(line.split(" ", 1)[1])]
    for line in bad:
        print(f"::error::commit {line!r} does not follow '<type>(<scope>): <summary>'")
    print(f"checked {len(log.splitlines())} commit(s), {len(bad)} bad")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
