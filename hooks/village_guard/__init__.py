"""Village guard: keeps a session that is explaining from changing the code."""

from __future__ import annotations

import os
from typing import List, Optional

from . import config, explain_rules, shell

FILE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def evaluate(event: dict, project_dir: Optional[str] = None) -> Optional[dict]:
    """The hook decision for one PreToolUse event, or None for no opinion."""
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input") or {}
    cwd = event.get("cwd") or os.getcwd()
    village = config.load(cwd, project_dir, event.get("session_id") or "")
    if village is None or not village.explaining:
        return None  # not a Village project, or not explaining: stay out of the way
    reasons: List[str] = []
    if tool in FILE_TOOLS:
        raw = tool_input.get("file_path") or tool_input.get("notebook_path")
        why = explain_rules.check_file_write(village, raw, cwd) if raw else None
        if why:
            reasons.append(why)
    elif tool == "Bash":
        command = tool_input.get("command") or ""
        commands = shell.split(command, cwd)
        if commands is None and "git" in command.split():
            reasons.append("/village:explain only explains: this git command could not be read, so it is not run")
        for cmd in commands or []:
            why = explain_rules.check_command(village, cmd)
            if why:
                reasons.append(why)
    return deny(reasons)


def deny(reasons: List[str]) -> Optional[dict]:
    if not reasons:
        return None
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "Village guard blocked this: " + "; ".join(dict.fromkeys(reasons)) + ".",
    }}
