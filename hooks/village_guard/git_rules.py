"""Rules for git and code-host commands run through the Bash tool.

Two kinds of finding:
  * DENY       always blocked (creating or merging pull/merge requests).
  * RESTRICTED needs the human's explicit OK (push, history rewrite, deleting
               branches/tags/work, merging into a protected branch). The
               project's `git.restricted_mode` decides whether Claude Code asks
               the human ("ask") or blocks it ("deny").
"""

from __future__ import annotations

import fnmatch
import os
import re
import subprocess
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

from .shell import SimpleCommand

DENY = "deny"
RESTRICTED = "restricted"


@dataclass
class Finding:
    kind: str
    reason: str
    fixable: bool = False  # the agent may retry after fixing its own input (e.g. a commit message)


_REF = re.compile(r"^(HEAD|ORIG_HEAD|FETCH_HEAD|@)([~^]\d*)*$|^[0-9a-f]{7,40}$|^[\w.-]+/[\w./-]+$|.*[~^]\d*$")
_GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
_PR_READ_ONLY = {"view", "list", "status", "diff", "checks", "checkout"}
_MR_READ_ONLY = {"view", "list", "diff", "checkout"}


def parse_git(argv: List[str], cwd: str) -> Optional[Tuple[str, List[str], str]]:
    """Return (subcommand, args, repo_dir) for a git command, else None."""
    if not argv or os.path.basename(argv[0]) != "git":
        return None
    i, repo_dir = 1, cwd
    while i < len(argv) and argv[i].startswith("-"):
        opt = argv[i]
        if opt in _GIT_VALUE_OPTS and i + 1 < len(argv):
            if opt == "-C":
                repo_dir = os.path.normpath(os.path.join(repo_dir, os.path.expanduser(argv[i + 1])))
            i += 2
            continue
        i += 1
    if i >= len(argv):
        return None
    return argv[i], argv[i + 1 :], repo_dir


def _short_flags(args: List[str]) -> str:
    """Letters from combined short flags: ['-fdx', '-n'] -> 'fdxn'."""
    return "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))


def _has(args: List[str], *names: str) -> bool:
    return any(a in names or any(a.startswith(n + "=") for n in names if n.startswith("--")) for a in args)


def current_branch(repo_dir: str) -> Optional[str]:
    try:
        out = subprocess.run(
            ["git", "-C", repo_dir, "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    branch = out.stdout.strip()
    return branch if out.returncode == 0 and branch else None


def is_protected(branch: str, patterns: List[str]) -> bool:
    return any(fnmatch.fnmatch(branch, p) for p in patterns)


def check_git(sub: str, args: List[str], repo_dir: str, protected: List[str],
              branch_of: Callable[[str], Optional[str]] = current_branch) -> List[Finding]:
    r = lambda why: [Finding(RESTRICTED, why)]  # noqa: E731
    flags = _short_flags(args)

    if sub == "push":
        return r("git push sends commits to the remote")
    if sub == "rebase" and not _has(args, "--abort", "--quit"):
        return r("git rebase rewrites commit history")
    if sub == "commit" and _has(args, "--amend"):
        return r("git commit --amend rewrites the last commit")
    if sub == "reset":
        before_paths = args[: args.index("--")] if "--" in args else args
        refs = [a for a in before_paths if not a.startswith("-")
                and not os.path.exists(os.path.join(repo_dir, a)) and _REF.match(a)]
        if _has(args, "--hard", "--soft", "--mixed", "--keep", "--merge") or refs:
            return r("git reset moves the branch or discards work")
    if sub == "branch":
        if _has(args, "--delete", "--move", "--force") or any(c in flags for c in "dDmMf"):
            return r("git branch is deleting, renaming or force-moving a branch")
    if sub == "tag" and (_has(args, "--delete", "--force") or any(c in flags for c in "df")):
        return r("git tag is deleting or moving a tag")
    if sub == "clean" and ("f" in flags or _has(args, "--force")):
        return r("git clean deletes untracked files")
    if sub == "checkout":
        if "--" in args or args == ["."] or _has(args, "--force") or any(c in flags for c in "fB"):
            return r("git checkout would discard local changes or reset a branch")
    if sub == "switch" and (_has(args, "--force-create", "--discard-changes", "--force") or any(c in flags for c in "Cf")):
        return r("git switch would reset a branch or discard changes")
    if sub == "restore":
        staged_only = (_has(args, "--staged") or "S" in flags) and not (_has(args, "--worktree") or "W" in flags)
        if not staged_only:
            return r("git restore discards changes in the working tree")
    if sub == "stash" and args[:1] and args[0] in ("drop", "clear"):
        return r("git stash drop/clear deletes stashed work")
    if sub == "reflog" and args[:1] and args[0] in ("expire", "delete"):
        return r("git reflog expire/delete removes recovery history")
    if sub == "gc" and any(a.startswith("--prune") for a in args):
        return r("git gc --prune deletes unreachable commits")
    if sub in ("filter-branch", "filter-repo", "replace", "update-ref"):
        return r(f"git {sub} rewrites history or refs")
    if sub == "worktree" and args[:1] and args[0] in ("remove", "prune"):
        return r("git worktree remove/prune deletes a worktree")
    if sub == "merge" and not _has(args, "--abort", "--continue", "--quit"):
        branch = branch_of(repo_dir)
        if branch and is_protected(branch, protected):
            return r(f"git merge into protected branch '{branch}'")
    return []


def check_code_host(argv: List[str]) -> List[Finding]:
    """Block creating or merging pull/merge requests by any route."""
    if not argv:
        return []
    tool = os.path.basename(argv[0])
    rest = argv[1:]
    deny = lambda why: [Finding(DENY, why)]  # noqa: E731
    if tool == "gh":
        if rest[:1] == ["pr"] and (len(rest) < 2 or rest[1] not in _PR_READ_ONLY):
            return deny("creating or changing pull requests is never allowed")
        if rest[:1] == ["api"] and any("pulls" in a or "/merges" in a for a in rest):
            return deny("calling the pull request API is never allowed")
    if tool == "glab":
        if rest[:1] == ["mr"] and (len(rest) < 2 or rest[1] not in _MR_READ_ONLY):
            return deny("creating or changing merge requests is never allowed")
        if rest[:1] == ["api"] and any("merge_requests" in a for a in rest):
            return deny("calling the merge request API is never allowed")
    if tool == "hub" and rest[:1] in (["pull-request"], ["merge"]):
        return deny("creating pull requests is never allowed")
    if tool in ("curl", "wget", "http", "https", "xh"):
        targets_pr = any(re.search(r"/pulls\b|merge_requests|/pullrequests", a) for a in rest)
        writes = any(a in ("-X", "--request", "-d", "--data", "--data-raw", "--json", "-F", "--form", "POST", "PUT", "PATCH")
                     or a.startswith(("-X", "--data", "--request=")) for a in rest)
        if targets_pr and (writes or tool in ("http", "https", "xh")):
            return deny("calling a pull/merge request API is never allowed")
    return []


CONVENTIONAL = re.compile(
    r"^(feat|fix|chore|docs|refactor|test|perf|build|ci|style|revert)\([a-z0-9][a-z0-9._/-]*\)!?: \S.*$")


def commit_message(args: List[str]) -> Optional[str]:
    """The first -m/--message value of a git commit or merge, if one is given."""
    for i, a in enumerate(args):
        if a in ("-m", "--message") and i + 1 < len(args):
            return args[i + 1]
        if a.startswith("--message="):
            return a.split("=", 1)[1]
        if a.startswith("-") and not a.startswith("--") and "m" in a[1:]:
            rest = a[a.index("m", 1) + 1:]
            if rest:
                return rest  # -m"subject" arrives as -msubject
            if i + 1 < len(args):
                return args[i + 1]  # -am "subject"
    return None


def check_commit_message(sub: str, args: List[str], convention: str) -> List[Finding]:
    """Commit and merge subjects must follow Conventional Commits: type(scope): summary."""
    if convention != "conventional" or sub not in ("commit", "merge"):
        return []
    if sub == "merge" and _has(args, "--abort", "--continue", "--quit"):
        return []
    message = commit_message(args)
    if message is None:
        return []
    subject = message.strip().splitlines()[0] if message.strip() else ""
    if CONVENTIONAL.match(subject) and len(subject) <= 100:
        return []
    return [Finding(DENY, f"commit subject '{subject[:80]}' does not follow the convention "
                          "'<type>(<scope>): <summary>' with type feat, fix, chore, docs, refactor, test, perf, "
                          "build, ci, style or revert, e.g. 'feat(refunds): reject duplicate refunds'. "
                          "Rewrite the message and commit again", fixable=True)]


_FALLBACK = [
    (re.compile(r"\b(gh\s+pr\s+(create|merge)|glab\s+mr\s+(create|merge)|hub\s+pull-request)\b"), DENY,
     "creating pull/merge requests is never allowed"),
    (re.compile(r"\bgit\b[^;&|]*\bpush\b"), RESTRICTED, "git push sends commits to the remote"),
    (re.compile(r"\bgit\b[^;&|]*\b(rebase|filter-branch|filter-repo|update-ref)\b"), RESTRICTED,
     "this git command rewrites history"),
    (re.compile(r"\bgit\b[^;&|]*\breset\b[^;&|]*--hard"), RESTRICTED, "git reset --hard discards work"),
    (re.compile(r"\bgit\b[^;&|]*--amend\b"), RESTRICTED, "git commit --amend rewrites the last commit"),
]


def fallback(command: str) -> List[Finding]:
    """Conservative regex check for commands the splitter could not parse."""
    return [Finding(kind, why) for pattern, kind, why in _FALLBACK if pattern.search(command)]


def check_command(cmd: SimpleCommand, protected: List[str],
                  branch_of: Callable[[str], Optional[str]] = current_branch) -> List[Finding]:
    findings = check_code_host(cmd.argv)
    parsed = parse_git(cmd.argv, cmd.cwd)
    if parsed:
        sub, args, repo_dir = parsed
        findings += check_git(sub, args, repo_dir, protected, branch_of)
    return findings
