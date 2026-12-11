"""Who may write where.

* Writes go only into repos listed in project.json with `write` access
  (plus the `.code-village/` records and temp/plan folders).
* Read-only agents (context, planner, reviewer, evaluator, explainer) write only
  their reports under `.code-village/`.
* The tester writes only files matching the repo's `test_globs`.
* The coder does not write test files.
* While a run is active, the main session (the Postmaster) writes only records.
* While /village:explain runs, nobody changes code: writes go only to .code-village/,
  and git commands that change a repo are blocked.
"""

from __future__ import annotations

import os
import re
import tempfile
from typing import List, Optional

from .config import VILLAGE_DIR, Village, repo_for
from .git_rules import DENY, Finding
from .shell import SimpleCommand

READ_ONLY_AGENTS = {"context", "planner", "reviewer", "evaluator", "explainer"}
DEFAULT_TEST_GLOBS = [
    "**/*_test.go", "**/testdata/**", "tests/**", "test/**", "**/test_*.py", "**/*_test.py",
    "**/conftest.py", "**/*.test.*", "**/*.spec.*", "**/__tests__/**", "src/test/**",
]
GIT_WRITES = {
    "add", "am", "apply", "branch", "checkout", "cherry-pick", "clean", "commit", "merge", "mv",
    "pull", "rebase", "reset", "restore", "revert", "rm", "stash", "switch", "tag",
}


def agent_name(agent_type: Optional[str]) -> str:
    """'village:tester' -> 'tester'; '' for the main session."""
    return (agent_type or "").split(":")[-1].strip().lower()


def glob_to_regex(pattern: str) -> "re.Pattern[str]":
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("^" + "".join(out) + "$")


def matches_any(rel_path: str, globs: List[str]) -> bool:
    rel = rel_path.replace(os.sep, "/")
    return any(glob_to_regex(g).match(rel) for g in globs)


def _inside(path: str, folder: str) -> bool:
    folder = os.path.realpath(folder)
    return path == folder or path.startswith(folder + os.sep)


def _scratch(path: str) -> bool:
    folders = [tempfile.gettempdir(), "/tmp", os.path.expanduser("~/.claude")]
    return any(_inside(path, f) for f in folders)


def check_file_write(village: Village, raw_path: str, cwd: str, agent_type: Optional[str]) -> List[Finding]:
    deny = lambda why: [Finding(DENY, why)]  # noqa: E731
    path = os.path.realpath(os.path.join(cwd, os.path.expanduser(raw_path)))
    who = agent_name(agent_type)

    if _inside(path, os.path.join(village.root, VILLAGE_DIR)):
        return []  # records and reports: every agent may write here
    if village.explaining:
        return deny(f"/village:explain only explains: it does not change code ({raw_path}). "
                    "This session is explaining; other sessions can still change code. Finish the explanation first")
    if who in READ_ONLY_AGENTS:
        return deny(f"the {who} agent is read-only: it may write only its report under .code-village/")

    repo = repo_for(village, path)
    if repo is None:
        if village.block_outside and not _scratch(path):
            return deny(f"{raw_path} is outside every repo listed in .code-village/project.json")
        return []
    if repo.access != "write":
        return deny(f"repo '{repo.name}' is read-only in .code-village/project.json")

    rel = os.path.relpath(path, repo.path)
    globs = repo.test_globs or DEFAULT_TEST_GLOBS
    is_test = matches_any(rel, globs)
    if who == "tester" and not is_test:
        return deny(f"the tester may only write test files (matching {globs}); {rel} is not one. "
                    "Report the needed production change instead.")
    if who == "coder" and is_test:
        return deny(f"the coder does not write tests; {rel} is a test file. The tester writes tests.")
    if who == "" and village.active:
        return deny("the Postmaster does not edit code during a run; delegate to village:coder "
                    "(code) or village:tester (tests). Records go in .code-village/. "
                    "To edit by hand, pause the run with /village:stop.")
    return []


def _only_lists(cmd: SimpleCommand) -> bool:
    """`git branch`, `git branch -a`, `--list`, `--contains`: reading, not creating."""
    after = cmd.argv[cmd.argv.index("branch") + 1:] if "branch" in cmd.argv else []
    names = [a for a in after if not a.startswith("-")]
    listing = {"-a", "-r", "--list", "-l", "--contains", "--merged", "--no-merged", "-v", "-vv", "--all", "--remotes"}
    return not names or any(a in listing for a in after)


def check_bash_scope(village: Village, cmd: SimpleCommand, sub: Optional[str], repo_dir: Optional[str]) -> List[Finding]:
    """Block git write commands aimed at read-only or unlisted repos, and all of them while explaining."""
    if not sub or sub not in GIT_WRITES or repo_dir is None:
        return []
    if village.explaining and not (sub == "branch" and _only_lists(cmd)):
        return [Finding(DENY, f"/village:explain only explains: git {sub} would change the repo")]
    target = os.path.realpath(repo_dir)
    repo = repo_for(village, target)
    if repo is None:
        if village.block_outside:
            return [Finding(DENY, f"git {sub} in {repo_dir}, which is not a repo listed in project.json")]
        return []
    if repo.access != "write":
        return [Finding(DENY, f"git {sub} in read-only repo '{repo.name}'")]
    return []
