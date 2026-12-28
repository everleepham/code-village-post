#!/usr/bin/env python3
"""Setting Village up in a repo, and the short "what to type next" card.

    next_steps.py show [--dir ROOT]                 the card: the version, the repos, what to type next
    next_steps.py hook                              SessionStart hook: one line for the human (silent outside Village)
    next_steps.py setup [--language L]              set Village up in this git repo, without questions
    next_steps.py add-repo NAME PATH                another repo to read (for flows and people's work across repos)
    next_steps.py language L                        the language explanations are written in

Village only reads code: every repo is read-only. Standard library only. Exit 2 with a message on bad input.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys


class NextError(Exception):
    pass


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


def plugin_version():
    """The installed plugin's version, from .claude-plugin/plugin.json next to this tool."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return str(_read(os.path.join(here, ".claude-plugin", "plugin.json"), {}).get("version") or "?")


def find_root(start=None):
    """The nearest folder holding .code-village/project.json, or None."""
    current = os.path.realpath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    while True:
        if os.path.isfile(os.path.join(current, ".code-village", "project.json")):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            return None
        current = parent


def _explanations(root):
    base = os.path.join(root, ".code-village", "explain")
    return [s for s in sorted(os.listdir(base)) if os.path.isfile(os.path.join(base, s, "selection.json"))] if os.path.isdir(base) else []


def card(root):
    """The short card: the version, the repos, the exact next command."""
    if not root:
        return (f"Village {plugin_version()} is installed but not set up in this repo.\n"
                "Next: /village:explain <what>   (it sets itself up the first time)")
    project = _read(os.path.join(root, ".code-village", "project.json"), {})
    names = [r.get("name") or r.get("path") for r in project.get("repos", []) if isinstance(r, dict)]
    slugs = _explanations(root)
    count = len(slugs)
    has_overview = any(_read(os.path.join(root, ".code-village", "explain", s, "selection.json"), {}).get("kind") == "overview" for s in slugs)
    lines = [f"Village {plugin_version()} · {', '.join(names) or os.path.basename(root)}"
             + (f" · {count} explanation{'s' if count != 1 else ''}" if count else ""),
             "Next, ask about any part of the code:"]
    if not has_overview:
        lines.append("  /village:explain the big picture       (new here? start with this)")
    lines += ["  /village:explain the part @<github login> just added",
             "  /village:explain the <name> flow        (follows it across your repos)",
             "  /village:explain <folder or file>",
             "Then: /village:ask <question> · /village:dashboard for the maps"]
    return "\n".join(lines)


def hook_line(root):
    """One line for the start of a Claude Code session; None outside Village."""
    if not root:
        return None
    return (f"Village {plugin_version()}: /village:explain the big picture to see the whole codebase, "
            "/village:explain <what> to understand one part, /village:dashboard for the maps.")


def _git_root(start):
    try:
        return subprocess.run(["git", "-C", start, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                              timeout=10, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        raise NextError("this folder is not a git repo: open Claude Code in the repo you want explained")


def setup(start=None, language="English"):
    """Set Village up in this git repo: this repo, read-only. Returns (root, created)."""
    here = os.path.realpath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    existing = find_root(here)
    if existing:
        return existing, False
    root = _git_root(here)
    if not language or len(language) > 40:
        raise NextError("language: a language name, e.g. English or Tiếng Việt")
    folder = os.path.join(root, ".code-village")
    os.makedirs(folder, exist_ok=True)
    name = os.path.basename(root)
    _write(os.path.join(folder, "project.json"), {
        "project": name,
        "repos": [{"name": name, "path": ".", "access": "read"}],
        "language": {"explain": language},
    })
    exclude = os.path.join(root, ".git", "info", "exclude")
    if os.path.isdir(os.path.dirname(exclude)):
        lines = open(exclude, encoding="utf-8").read().splitlines() if os.path.exists(exclude) else []
        if ".code-village/" not in lines:
            with open(exclude, "a", encoding="utf-8") as handle:
                handle.write(("\n" if lines and lines[-1] else "") + ".code-village/\n")
    return root, True


def add_repo(root, name, path):
    """Another repo Village may read: a service a flow goes through, a shared library."""
    if not root:
        raise NextError("Village is not set up here: run /village:init or /village:explain first")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}", name or ""):
        raise NextError("NAME: letters, digits, dots, dashes and underscores")
    full = os.path.realpath(os.path.join(root, os.path.expanduser(path)))
    if not os.path.exists(os.path.join(full, ".git")):
        raise NextError(f"{path} is not a git repo")
    p = os.path.join(root, ".code-village", "project.json")
    project = _read(p, {})
    repos = [r for r in project.get("repos", []) if isinstance(r, dict) and r.get("name") != name]
    if any(os.path.realpath(os.path.join(root, os.path.expanduser(r.get("path", ".")))) == full for r in repos):
        raise NextError(f"{path} is already listed")
    rel = full if os.path.isabs(os.path.expanduser(path)) else os.path.relpath(full, root)
    repos.append({"name": name, "path": rel, "access": "read"})
    project["repos"] = repos
    _write(p, project)
    return f"added {name} ({rel}), read-only"


def set_language(root, language):
    if not root:
        raise NextError("Village is not set up here: run /village:init or /village:explain first")
    if not language or len(language) > 40:
        raise NextError("language: a language name, e.g. English or Tiếng Việt")
    p = os.path.join(root, ".code-village", "project.json")
    project = _read(p, {})
    project.setdefault("language", {})["explain"] = language.strip()
    _write(p, project)
    return f"explanations are written in {language.strip()}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    sub.add_parser("hook")
    for name in ("setup", "explain-setup"):  # explain-setup: the name skills of 0.12 used
        s = sub.add_parser(name)
        s.add_argument("--language", default="English")
    s = sub.add_parser("add-repo"); s.add_argument("name"); s.add_argument("path")
    s = sub.add_parser("language"); s.add_argument("language")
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
        elif a.cmd in ("setup", "explain-setup"):
            root, created = setup(a.dir, a.language)
            print(("Set up Village here (it only reads: nothing in the repo changes).\n" if created else "") + card(root))
        elif a.cmd == "add-repo":
            print(add_repo(find_root(a.dir), a.name, a.path))
        elif a.cmd == "language":
            print(set_language(find_root(a.dir), a.language))
    except NextError as exc:
        print(f"next_steps: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
