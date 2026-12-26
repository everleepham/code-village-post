"""The one rule: a session that is explaining does not change the code.

While /village:explain runs, its session may write only Village's own records
(.code-village/) and temporary files, and may run only git commands that read.
Other Claude Code sessions on the same repo are never affected.
"""

from __future__ import annotations

import os
import tempfile
from typing import List, Optional, Tuple

from .config import VILLAGE_DIR, Village
from .shell import SimpleCommand

# git commands that only read; every other git command changes something
GIT_READS = {"log", "show", "diff", "status", "blame", "annotate", "grep", "ls-files", "ls-tree", "rev-parse", "rev-list",
             "merge-base", "describe", "shortlog", "cat-file", "for-each-ref", "name-rev", "whatchanged", "show-ref",
             "count-objects", "version", "help", "fetch", "range-diff", "reflog"}
BRANCH_LISTING = {"-a", "-r", "--list", "-l", "--contains", "--no-contains", "--merged", "--no-merged", "-v", "-vv",
                  "--all", "--remotes", "--show-current"}
_GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}


def parse_git(argv: List[str], cwd: str) -> Optional[Tuple[str, List[str], str]]:
    """(subcommand, args, repo folder) for a git command, else None."""
    if not argv or os.path.basename(argv[0]) != "git":
        return None
    i, repo_dir = 1, cwd
    while i < len(argv) and argv[i].startswith("-"):
        if argv[i] in _GIT_VALUE_OPTS and i + 1 < len(argv):
            if argv[i] == "-C":
                repo_dir = os.path.normpath(os.path.join(repo_dir, os.path.expanduser(argv[i + 1])))
            i += 2
            continue
        i += 1
    if i >= len(argv):
        return None
    return argv[i], argv[i + 1:], repo_dir


def _inside(path: str, folder: str) -> bool:
    folder = os.path.realpath(folder)
    return path == folder or path.startswith(folder + os.sep)


def check_file_write(village: Village, raw_path: str, cwd: str) -> Optional[str]:
    """Why this file write is refused, or None."""
    if not village.explaining:
        return None
    path = os.path.realpath(os.path.join(cwd, os.path.expanduser(raw_path)))
    allowed = [os.path.join(village.root, VILLAGE_DIR), tempfile.gettempdir(), "/tmp", os.path.expanduser("~/.claude")]
    if any(_inside(path, folder) for folder in allowed):
        return None
    return (f"/village:explain only explains: it does not change code ({raw_path}). This session is explaining; "
            "other sessions can still change code. Finish the explanation first")


def check_command(village: Village, cmd: SimpleCommand) -> Optional[str]:
    """Why this command is refused, or None. Only git commands are looked at."""
    if not village.explaining:
        return None
    parsed = parse_git(cmd.argv, cmd.cwd)
    if not parsed:
        return None
    sub, args, _ = parsed
    if sub in GIT_READS:
        return None
    if sub == "branch" and (not [a for a in args if not a.startswith("-")] or any(a in BRANCH_LISTING for a in args)):
        return None  # listing branches, not making one
    if sub == "stash" and args and args[0] in ("list", "show"):
        return None  # a bare `git stash` stashes: it changes the working tree
    if sub in ("remote", "tag", "worktree", "notes", "config") and (not args or args[0] in ("list", "show", "-l", "--list", "--get", "-v")):
        return None  # with nothing after it, these list
    return f"/village:explain only explains: git {sub} would change the repo"
