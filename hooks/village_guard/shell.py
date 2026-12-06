"""Split a shell command line into simple commands.

This is not a full shell parser. It is good enough to find each command in
`a && b; c | d`, inside `$( ... )` and in subshells, and to follow `cd` so
later commands know their working directory. Anything it cannot parse is
reported as unparsable so the caller can fall back to a conservative check.
"""

from __future__ import annotations

import os
import shlex
from dataclasses import dataclass
from typing import List, Optional

_OPERATOR_CHARS = set(";&|()<>")
_WRAPPERS = {"sudo", "command", "env", "nohup", "time", "nice", "exec", "builtin"}


@dataclass
class SimpleCommand:
    argv: List[str]
    cwd: str


def _tokens(command: str) -> Optional[List[str]]:
    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=";&|()<>")
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        return list(lexer)
    except ValueError:
        return None


def _strip_prefix(argv: List[str]) -> List[str]:
    """Drop leading VAR=value assignments and wrappers like sudo/env."""
    i = 0
    while i < len(argv):
        word = argv[i]
        if "=" in word and not word.startswith("-") and word.split("=", 1)[0].isidentifier():
            i += 1
            continue
        if word in _WRAPPERS:
            i += 1
            # skip wrapper flags such as `sudo -u root` or `env -i`
            while i < len(argv) and argv[i].startswith("-"):
                i += 1
            continue
        break
    return argv[i:]


def split(command: str, cwd: str) -> Optional[List[SimpleCommand]]:
    tokens = _tokens(command)
    if tokens is None:
        return None
    commands: List[SimpleCommand] = []
    current: List[str] = []
    here = cwd

    def flush() -> None:
        nonlocal here
        argv = _strip_prefix([t for t in current if t != "$"])
        current.clear()
        if not argv:
            return
        if argv[0] == "cd":
            target = argv[1] if len(argv) > 1 else os.path.expanduser("~")
            if target != "-":
                here = os.path.normpath(os.path.join(here, os.path.expanduser(target)))
            return
        commands.append(SimpleCommand(argv=argv, cwd=here))

    for token in tokens:
        if token and all(ch in _OPERATOR_CHARS for ch in token):
            flush()
        elif token.endswith("$") and token != "$":
            # `foo$(bar)` arrives as `foo$`, `(`, ...: keep the word, drop the `$`
            current.append(token[:-1])
        else:
            current.append(token)
    flush()
    return commands
