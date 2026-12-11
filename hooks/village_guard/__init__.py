"""Village guard: PreToolUse checks for git safety and write scope."""

from __future__ import annotations

import os
from typing import List, Optional

from . import config, git_rules, scope_rules, shell
from .git_rules import DENY, RESTRICTED, Finding

FILE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def evaluate(event: dict, project_dir: Optional[str] = None, branch_of=git_rules.current_branch) -> Optional[dict]:
    """Return the hook decision for one PreToolUse event, or None for no opinion."""
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input") or {}
    cwd = event.get("cwd") or os.getcwd()
    village = config.load(cwd, project_dir, event.get("session_id") or "")
    if village is None:
        return None  # not a Village project: stay out of the way

    findings: List[Finding] = []
    if tool in FILE_TOOLS:
        raw = tool_input.get("file_path") or tool_input.get("notebook_path")
        if raw:
            findings += scope_rules.check_file_write(village, raw, cwd, event.get("agent_type"))
    elif tool == "Bash":
        command = tool_input.get("command") or ""
        commands = shell.split(command, cwd)
        if commands is None:
            findings += git_rules.fallback(command)
        else:
            for cmd in commands:
                findings += git_rules.check_command(cmd, village.protected_branches, branch_of)
                parsed = git_rules.parse_git(cmd.argv, cmd.cwd)
                if parsed:
                    findings += scope_rules.check_bash_scope(village, cmd, parsed[0], parsed[2])
                    findings += git_rules.check_commit_message(parsed[0], parsed[1], village.commit_convention)
    return decide(findings, village.restricted_mode)


def decide(findings: List[Finding], restricted_mode: str) -> Optional[dict]:
    if not findings:
        return None
    denied = [f.reason for f in findings if f.kind == DENY]
    restricted = [f.reason for f in findings if f.kind == RESTRICTED]
    if denied or restricted_mode == "deny":
        reasons = denied + restricted
        decision = "deny"
        hard = [f for f in findings if not f.fixable]
        text = "Village guard blocked this: " + "; ".join(dict.fromkeys(reasons)) + "."
        if hard:
            text += " Do not retry another way. If the human explicitly wants it, tell them what to run themselves." 
    else:
        decision = "ask"
        text = ("Village guard: " + "; ".join(dict.fromkeys(restricted)) +
                ". This needs the human's explicit OK.")
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": text,
        }
    }
