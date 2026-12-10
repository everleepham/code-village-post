"""Load the Village project config and run state for the guard hooks.

The guard is active only when the project has `.code-village/project.json`.
Everything here uses the standard library so the hook runs on any machine
with Python 3.10+.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import List, Optional

VILLAGE_DIR = ".code-village"

DEFAULT_PROTECTED = ["main", "master", "develop", "release/*"]


@dataclass
class Repo:
    name: str
    path: str  # absolute, resolved
    access: str  # "write" or "read"
    test_globs: List[str] = field(default_factory=list)


@dataclass
class Village:
    root: str  # absolute path of the project (main repo)
    repos: List[Repo]
    protected_branches: List[str]
    restricted_mode: str  # "ask" or "deny"
    block_outside: bool
    commit_convention: str  # "conventional" or "none"
    active: bool  # a /village:start run is in progress
    explaining: str = ""  # slug of a /village:explain session in progress (read-only)

    @property
    def records_dir(self) -> str:
        return os.path.join(self.root, VILLAGE_DIR)


def _real(path: str) -> str:
    return os.path.realpath(os.path.expanduser(path))


def find_root(cwd: str, project_dir: Optional[str]) -> Optional[str]:
    """Return the project root that holds .code-village/project.json, if any."""
    candidates = []
    if project_dir:
        candidates.append(project_dir)
    current = _real(cwd) if cwd else None
    while current:
        candidates.append(current)
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    for candidate in candidates:
        if os.path.isfile(os.path.join(candidate, VILLAGE_DIR, "project.json")):
            return _real(candidate)
    return None


def _read_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load(cwd: str, project_dir: Optional[str]) -> Optional[Village]:
    root = find_root(cwd, project_dir)
    if root is None:
        return None
    project = _read_json(os.path.join(root, VILLAGE_DIR, "project.json"))
    state = _read_json(os.path.join(root, VILLAGE_DIR, "state.json"))

    repos: List[Repo] = []
    for entry in project.get("repos", []) or []:
        if not isinstance(entry, dict) or not entry.get("path"):
            continue
        raw = entry["path"]
        absolute = raw if os.path.isabs(os.path.expanduser(raw)) else os.path.join(root, raw)
        repos.append(
            Repo(
                name=str(entry.get("name") or raw),
                path=_real(absolute),
                access="write" if entry.get("access") == "write" else "read",
                test_globs=[str(g) for g in entry.get("test_globs", []) or []],
            )
        )
    if not any(r.path == root for r in repos):
        # The main repo is always in scope with write access.
        repos.insert(0, Repo(name=os.path.basename(root), path=root, access="write"))

    git_cfg = project.get("git", {}) or {}
    scope_cfg = project.get("scope", {}) or {}
    mode = git_cfg.get("restricted_mode", "ask")
    return Village(
        root=root,
        repos=repos,
        protected_branches=list(project.get("protected_branches") or DEFAULT_PROTECTED),
        restricted_mode=mode if mode in ("ask", "deny") else "ask",
        block_outside=bool(scope_cfg.get("block_outside_repos", True)),
        commit_convention="none" if git_cfg.get("commit_convention") == "none" else "conventional",
        active=bool(state.get("active", False)),
        explaining=_explaining(root),
    )


def _explaining(root: str) -> str:
    """The slug in .code-village/explain/ACTIVE while /village:explain runs, else ""."""
    try:
        with open(os.path.join(root, VILLAGE_DIR, "explain", "ACTIVE"), encoding="utf-8") as handle:
            return handle.read().strip()[:60] or "explain"
    except OSError:
        return ""


def repo_for(village: Village, path: str) -> Optional[Repo]:
    """Return the most specific listed repo that contains `path`."""
    target = _real(path)
    best: Optional[Repo] = None
    for repo in village.repos:
        if target == repo.path or target.startswith(repo.path + os.sep):
            if best is None or len(repo.path) > len(best.path):
                best = repo
    return best
