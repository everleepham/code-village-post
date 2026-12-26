"""Where the Village project is, and whether this Claude Code session is explaining."""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from typing import Optional

VILLAGE_DIR = ".code-village"
EXPLAIN_LOCK_HOURS = 2      # a lock left by an interrupted explanation stops counting after this
EXPLAIN_ANY_MINUTES = 30    # a lock without a session (old Claude Code) holds every session, so it lapses sooner


@dataclass
class Village:
    root: str
    explaining: str = ""  # the slug this session is explaining, or ""


def _real(path: str) -> str:
    return os.path.realpath(os.path.expanduser(path))


def find_root(cwd: str, project_dir: Optional[str]) -> Optional[str]:
    """The project root that holds .code-village/project.json, if any."""
    candidates = [project_dir] if project_dir else []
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


def explaining(root: str, session_id: str = "") -> str:
    """The slug this session is explaining with /village:explain, else "".

    Each explanation locks only the Claude Code session that runs it
    (.code-village/explain/locks/<session id>.json), so other sessions on the
    same repo keep working. A lock named "any" holds every session.
    """
    folder = os.path.join(root, VILLAGE_DIR, "explain", "locks")
    now = time.time()
    names = ([session_id] if session_id and re.fullmatch(r"[A-Za-z0-9_-]{8,80}", session_id) else []) + ["any"]
    for name in names:
        lock = _read_json(os.path.join(folder, name + ".json"))
        since = lock.get("since") if isinstance(lock.get("since"), (int, float)) else 0
        limit = EXPLAIN_ANY_MINUTES * 60 if name == "any" else EXPLAIN_LOCK_HOURS * 3600
        if lock.get("slug") and now - since < limit:
            return str(lock["slug"])[:60]
    return ""


def load(cwd: str, project_dir: Optional[str], session_id: str = "") -> Optional[Village]:
    root = find_root(cwd, project_dir)
    if root is None:
        return None
    return Village(root=root, explaining=explaining(root, session_id))
