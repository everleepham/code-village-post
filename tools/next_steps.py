#!/usr/bin/env python3
"""What to type next: the short card every Village command ends with, and the way of working.

Village has three ways of working, stored as `style` in .code-village/project.json:
  learn    Write code + explain: questions, a plan, small steps you approve one by one, a handover.
  fast     Write code fast: you approve the plan and the merge; the steps run without stopping.
  explain  Explain only: no code changes; /village:explain and /village:ask.

    next_steps.py show [--dir ROOT]                 the card: where you are and the exact next command
    next_steps.py hook                              SessionStart hook: one line for the human (silent outside Village)
    next_steps.py set-style <learn|fast|explain> [--write REPO ...]
                                                    switch the way of working (--write: repos Village may change)
    next_steps.py explain-setup [--language L]      set up explain only in this git repo, without questions

Standard library only. Exit 2 with a message on bad input.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

STYLES = {
    "learn": "Write code + explain",
    "fast": "Write code fast",
    "explain": "Explain only",
}


class NextError(Exception):
    pass


def plugin_version():
    """The installed plugin's version, from .claude-plugin/plugin.json next to this tool."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return str(_read(os.path.join(here, ".claude-plugin", "plugin.json"), {}).get("version") or "?")


def find_root(start=None):
    """The nearest folder holding .code-village/, or None."""
    current = os.path.realpath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    while True:
        if os.path.isfile(os.path.join(current, ".code-village", "project.json")):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            return None
        current = parent


def _read(path, default):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def _write(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(tmp, path)


def style_of(project):
    style = project.get("style")
    if style in STYLES:
        return style
    repos = [r for r in project.get("repos", []) if isinstance(r, dict)]
    # set up before styles existed: a project nobody may change is for explaining
    return "learn" if any(r.get("access") == "write" for r in repos) else "explain"


def _branch_exists(path, branch):
    try:
        out = subprocess.run(["git", "-C", path, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"],
                             capture_output=True, timeout=10)
        return out.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return True  # cannot tell: do not send the human on a chase


def card(root):
    """The short card: way of working, where things stand, the exact next command."""
    if not root:
        return (f"Village {plugin_version()} is installed but not set up in this repo.\n"
                "Next: /village:init   (about a minute; it asks how you want to work)")
    project = _read(os.path.join(root, ".code-village", "project.json"), {})
    state = _read(os.path.join(root, ".code-village", "state.json"), {})
    style = style_of(project)
    repos = [r for r in project.get("repos", []) if isinstance(r, dict)]
    names = [r.get("name") or r.get("path") for r in repos]
    lines = [f"Village {plugin_version()} · {STYLES[style]} · {', '.join(names) or os.path.basename(root)}"]

    if style == "explain":
        lines += ["Next, ask about any part of the code:",
                  "  /village:explain the part @<github login> just added",
                  "  /village:explain the <name> flow        (follows it across your repos)",
                  "  /village:explain <folder or file>",
                  "Then: /village:ask <question> to dig deeper · /village:dashboard for the map"]
    elif state.get("active"):
        gate, step = state.get("gate") or {}, state.get("step") or {}
        where = state.get("phase", "")
        if step.get("total"):
            where = f"step {step.get('current', 0)} of {step['total']}" if where == "step" else where
        lines.append(f"Task: {state.get('task', '?')} · now: {where}")
        if gate.get("open"):
            lines += ["A letter is waiting for you.",
                      "Next: answer it on the dashboard (/village:dashboard) or here in the chat."]
        else:
            lines.append("Next: /village:start --resume   (continues where it stopped)")
        lines.append("Stop the task: /village:stop")
    else:
        writable = [r for r in repos if r.get("access") == "write"]
        feature, base = project.get("feature_branch", ""), project.get("base_branch", "")
        if not writable:
            lines += ["Village may not change any repo yet.",
                      "Next: /village:mode   (pick this mode again and say which repo it may change)"]
        else:
            n = 1
            lines.append("Next:")
            for r in writable:
                path = os.path.realpath(os.path.join(root, os.path.expanduser(r.get("path", "."))))
                if feature and not _branch_exists(path, feature):
                    where = "" if r.get("path", ".") == "." else f"-C {r.get('path')} "
                    lines.append(f"  {n}. git {where}switch -c {feature} {base}   (your branch for this work, once)")
                    n += 1
            lines.append(f"  {n}. /village:start <what you want built>")
            lines.append("     e.g. /village:start add a retry when the stock API times out")
            if style == "fast":
                lines.append("You approve the plan; Village builds and tests every step, then you approve the merge.")
            else:
                lines.append("Village asks a few questions and shows a plan, then builds in small steps you approve.")
    lines.append("Change how Village works: /village:mode")
    return "\n".join(lines)


def hook_line(root):
    """One line for the start of a Claude Code session; None outside Village."""
    if not root:
        return None
    project = _read(os.path.join(root, ".code-village", "project.json"), {})
    state = _read(os.path.join(root, ".code-village", "state.json"), {})
    style = style_of(project)
    if style != "explain" and state.get("active"):
        if (state.get("gate") or {}).get("open"):
            return f"Village: a letter is waiting for you in task '{state.get('task', '?')}'. /village:dashboard to answer it, /village:status for where things stand."
        return f"Village: task '{state.get('task', '?')}' stopped midway. /village:start --resume to continue, /village:stop to end it."
    nxt = "/village:explain <what>" if style == "explain" else "/village:start <what you want built>"
    return f"Village {plugin_version()} ({STYLES[style]}): next, {nxt}. /village:mode to change how it works."


def set_style(root, style, write=()):
    if not root:
        raise NextError("Village is not set up here: run /village:init")
    if style not in STYLES:
        raise NextError(f"style must be one of: {', '.join(STYLES)}")
    path = os.path.join(root, ".code-village", "project.json")
    project = _read(path, {})
    repos = [r for r in project.get("repos", []) if isinstance(r, dict)]
    names = {r.get("name") for r in repos}
    unknown = [w for w in write if w not in names]
    if unknown:
        raise NextError(f"not a repo of this project: {', '.join(unknown)} (repos: {', '.join(sorted(n for n in names if n))})")
    if style == "explain" and write:
        raise NextError("explain only changes no repo: leave out --write")
    for r in repos:
        if r.get("name") in write:
            r["access"] = "write"
    project["style"] = style
    if style == "fast":
        project["mode"] = "light"
    elif style == "learn" and project.get("mode") not in ("full", "light"):
        project["mode"] = "full"
    if style != "explain":
        name = project.get("project") or os.path.basename(root)
        project.setdefault("feature_branch", f"feature/{name}")
        project.setdefault("base_branch", _current_branch(root) or "main")
    _write(path, project)
    return card(root)


def _current_branch(path):
    try:
        out = subprocess.run(["git", "-C", path, "branch", "--show-current"], capture_output=True, text=True, timeout=10)
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def explain_setup(start=None, language="English"):
    """Explain only, set up without questions: this repo, read-only. Returns (root, created)."""
    here = os.path.realpath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    existing = find_root(here)
    if existing:
        return existing, False
    try:
        root = subprocess.run(["git", "-C", here, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                              timeout=10, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        raise NextError("this folder is not a git repo: open Claude Code in the repo you want explained")
    if not language or len(language) > 40:
        raise NextError("language: a language name, e.g. English or Tiếng Việt")
    folder = os.path.join(root, ".code-village")
    os.makedirs(folder, exist_ok=True)
    name = os.path.basename(root)
    _write(os.path.join(folder, "project.json"), {
        "project": name, "style": "explain",
        "repos": [{"name": name, "path": ".", "access": "read"}],
        "rules_files": [], "language": {"work": "en", "explain": language},
        "git": {"restricted_mode": "ask", "commit_convention": "conventional"},
        "scope": {"block_outside_repos": True},
    })
    if not os.path.exists(os.path.join(folder, "state.json")):
        _write(os.path.join(folder, "state.json"), {"version": 1, "project": name, "active": False, "phase": "idle"})
    exclude = os.path.join(root, ".git", "info", "exclude")
    if os.path.isdir(os.path.dirname(exclude)):
        lines = open(exclude, encoding="utf-8").read().splitlines() if os.path.exists(exclude) else []
        if ".code-village/" not in lines:
            with open(exclude, "a", encoding="utf-8") as handle:
                handle.write(("\n" if lines and lines[-1] else "") + ".code-village/\n")
    return root, True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    sub.add_parser("hook")
    s = sub.add_parser("set-style")
    s.add_argument("style", choices=sorted(STYLES))
    s.add_argument("--write", action="append", default=[], help="a repo (by name) Village may change")
    s = sub.add_parser("explain-setup")
    s.add_argument("--language", default="English")
    a = parser.parse_args(argv)
    try:
        if a.cmd == "hook":
            start = a.dir
            try:  # Claude Code passes the session's folder on stdin
                start = start or json.load(sys.stdin).get("cwd")
            except (ValueError, AttributeError, OSError):
                pass
            line = hook_line(find_root(start))
            if line:
                print(json.dumps({"systemMessage": line}))
            return 0
        if a.cmd == "show":
            print(card(find_root(a.dir)))
        elif a.cmd == "set-style":
            print(set_style(find_root(a.dir), a.style, a.write))
        elif a.cmd == "explain-setup":
            root, created = explain_setup(a.dir, a.language)
            print(("Set up Village here to explain code (nothing in the repo changes).\n" if created else "") + card(root))
    except NextError as exc:
        print(f"next_steps: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
