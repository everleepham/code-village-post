#!/usr/bin/env python3
"""Code anatomy: the functions, methods, interfaces, structs and classes of a part of the code,
and how they connect (who calls whom, which struct implements which interface, in which file).

The code map shows the big parts; the anatomy opens them up. Every symbol comes from the code
itself (file and line checked), so an agent can only draw what really exists.

    anatomy.py [--dir ROOT] [--anatomy FILE] <command>

    scan [--repo R] PATH ...                 list the symbols in files or folders (writes nothing)
    add REF ... [--repo R] [--node N] [--note TEXT] [--diff-base REF]
                                             add symbols; REF is path:Name, path:Type.Method or path:*
    link FROM TO --kind calls|implements|uses|embeds|inherits [--label TEXT] [--line N] [--force]
    auto                                     add every call, implements, embeds and uses edge found
                                             between the symbols already added
    unlink FROM TO                           remove an edge
    remove REF                               remove a symbol and its edges
    note REF --text TEXT                     a short plain note on a symbol
    validate                                 every symbol still exists where it says; every edge has both ends
    show                                     the symbols and edges, as text

  Outside the code, and a simulation of the code running:
    service NAME --evidence path:LINE [--match TEXT] [--what broker|stream|subject|queue|topic|database|api|service]
                                             something outside the code (a NATS server, a stream, a table), only
                                             if that line of code uses it (it must contain TEXT, default NAME)
    run ID --title TEXT                      start (or restart) a simulation of one real case
    step RUN --at REF --kind K --text TEXT [--to REF] [--line N] [--carries TEXT]
                                             one step: start, do, call, return, send, receive or stop
                                             (stop: the code goes no further, say what is missing; nothing is added)

FILE defaults to .code-village/anatomy.json. For /village:explain use
.code-village/explain/<slug>/anatomy.json: symbols the explained commits added or changed
are then marked by themselves. Elsewhere --diff-base REF marks what changed since REF.

Parsers: Python (exact, with the ast module), Go and TypeScript/JavaScript (careful text
parsing). Other languages: add a symbol with --line N --kind func|type|... and it is checked
against that line. Standard library only. Exit 2 with a message on bad input.
"""

from __future__ import annotations

import argparse
import ast
import bisect
import json
import os
import re
import subprocess
import sys
from typing import Dict, List, Optional, Tuple

MAX_SYMBOLS = 60
MAX_RUNS, MAX_STEPS = 5, 40
STEP_KINDS = ("start", "do", "call", "return", "send", "receive", "stop")
SERVICE_WHAT = ("broker", "stream", "subject", "queue", "topic", "database", "api", "service")
KINDS = ("func", "method", "interface", "struct", "class", "type")
EDGE_KINDS = ("calls", "implements", "uses", "embeds", "inherits")
LANG = {".py": "python", ".go": "go", ".ts": "ts", ".tsx": "ts", ".js": "ts", ".jsx": "ts", ".mjs": "ts", ".cjs": "ts"}
SKIP_DIRS = {".git", "node_modules", "vendor", "__pycache__", ".venv", "venv", "dist", "build", ".code-village"}
NOT_CALLS = {"if", "for", "while", "switch", "catch", "return", "function", "func", "make", "len", "cap", "append", "new",
             "panic", "recover", "copy", "delete", "close", "print", "println", "typeof", "await", "super", "sizeof", "elif",
             "and", "or", "not", "in", "is", "with", "assert", "lambda", "yield", "go", "defer", "select", "case", "range"}


class AnatomyError(Exception):
    pass


# ---------------------------------------------------------------- reading code

def _mask(src: str, lang: str) -> str:
    """The source with comments and string contents blanked (same length, same lines)."""
    out, i, n = list(src), 0, len(src)

    def blank(a, b):
        for k in range(a, min(b, n)):
            if out[k] != "\n":
                out[k] = " "
    while i < n:
        if src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            blank(i, j); i = j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            blank(i, j); i = j
        elif src[i] in "\"'`":
            q, j = src[i], i + 1
            while j < n:
                if src[j] == "\\" and not (lang == "go" and q == "`"):
                    j += 2; continue
                if src[j] == q:
                    break
                if src[j] == "\n" and q != "`":
                    break
                j += 1
            blank(i + 1, j); i = j + 1
        else:
            i += 1
    return "".join(out)


def _block_end(text: str, open_at: int) -> int:
    depth = 0
    for k in range(open_at, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return k
    return len(text) - 1


class _Lines:
    def __init__(self, text: str):
        self.starts = [0] + [m.end() for m in re.finditer(r"\n", text)]

    def of(self, offset: int) -> int:
        return bisect.bisect_right(self.starts, offset)


def _calls(body: str) -> List[str]:
    names = re.findall(r"(?:(?<![\w.])|(?<=\.))([A-Za-z_]\w*)\s*(?:<[^<>()]*>)?\s*\(", body)
    return sorted({n for n in names if n not in NOT_CALLS})


def _sig(line: str) -> str:
    line = re.sub(r"\s+", " ", line.strip().rstrip("{").strip())
    return line[:140]


def _sym(name, kind, line, end, sig, container="", **extra):
    return {"name": name, "short": name.split(".")[-1], "kind": kind, "line": line, "end": end, "signature": sig,
            "container": container, **extra}


def parse_python(src: str) -> List[dict]:
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        raise AnatomyError(f"cannot parse this Python file: {exc.msg} (line {exc.lineno})")
    lines = src.splitlines()
    out = []

    def calls(node):
        names = set()
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call):
                f = sub.func
                if isinstance(f, ast.Name):
                    names.add(f.id)
                elif isinstance(f, ast.Attribute):
                    names.add(f.attr)
        return sorted(names - NOT_CALLS)

    def types_in(node):
        names = set()
        for a in [*node.args.args, *node.args.kwonlyargs, *node.args.posonlyargs]:
            if a.annotation is not None:
                names |= {n.id for n in ast.walk(a.annotation) if isinstance(n, ast.Name)}
                names |= {n.value for n in ast.walk(a.annotation) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        if node.returns is not None:
            names |= {n.id for n in ast.walk(node.returns) if isinstance(n, ast.Name)}
        return sorted(names)

    def fn(node, container=""):
        kind = "method" if container else "func"
        name = f"{container}.{node.name}" if container else node.name
        out.append(_sym(name, kind, node.lineno, node.end_lineno or node.lineno, _sig(lines[node.lineno - 1]), container,
                        calls=calls(node), types=types_in(node)))

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn(node)
        elif isinstance(node, ast.ClassDef):
            bases = [b.id if isinstance(b, ast.Name) else b.attr if isinstance(b, ast.Attribute) else "" for b in node.bases]
            meta = [k.value.id for k in node.keywords if k.arg == "metaclass" and isinstance(k.value, ast.Name)]
            iface = bool({"Protocol", "ABC"} & set(bases)) or "ABCMeta" in meta
            methods = [b.name for b in node.body if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef))]
            held = set()
            for b in node.body:  # fields: `store: Store` in the class, or annotated __init__ arguments
                if isinstance(b, ast.AnnAssign):
                    held |= {n.id for n in ast.walk(b.annotation) if isinstance(n, ast.Name)}
                if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)) and b.name == "__init__":
                    held |= set(types_in(b))
            out.append(_sym(node.name, "interface" if iface else "class", node.lineno, node.end_lineno or node.lineno,
                            _sig(lines[node.lineno - 1]), bases=[b for b in bases if b and b not in ("Protocol", "ABC", "object")],
                            methods=methods, types=sorted(held), structural="Protocol" in bases))
            for b in node.body:
                if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    fn(b, node.name)
    return out


GO_FUNC = re.compile(r"^func\s*(?:\(\s*(?:\w+\s+)?\*?\s*(\w+)(?:\[[^\]]*\])?\s*\))?\s*(\w+)\s*(?:\[[^\]]*\])?\s*\(", re.M)
GO_TYPE = re.compile(r"^(?:type\s+|[ \t]+)(\w+)(?:\[[^\]]*\])?\s+(interface|struct)\s*\{", re.M)
GO_OTHER = re.compile(r"^type\s+(\w+)(?:\[[^\]]*\])?\s+(?!interface\b|struct\b|=)(\S[^\n]*)", re.M)


def _go_body(text: str, start: int) -> Tuple[int, int]:
    """From just after a func's '(' to its body: (open brace, close brace), or (-1, -1) without a body.

    Go inserts a semicolon at the end of a line, so a body's '{' is always on the
    signature's last line: a line break outside brackets means there is no body.
    """
    depth, k = 1, start
    while k < len(text):
        c = text[k]
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
        elif c == "{" and depth == 0:
            if re.search(r"\b(interface|struct)\s*$", text[max(0, k - 12):k]):
                k = _block_end(text, k) + 1
                continue
            return k, _block_end(text, k)
        elif c == "\n" and depth == 0:
            return -1, -1
        k += 1
    return -1, -1


def parse_go(src: str) -> List[dict]:
    text, lines = _mask(src, "go"), src.splitlines()
    at = _Lines(text)
    out = []
    for m in GO_FUNC.finditer(text):
        recv, name = m.group(1), m.group(2)
        open_at, close_at = _go_body(text, m.end())
        line = at.of(m.start())
        end = at.of(close_at) if close_at >= 0 else line
        body = text[open_at:close_at] if open_at >= 0 else ""
        signature = text[m.start():open_at if open_at >= 0 else m.end()]
        out.append(_sym(f"{recv}.{name}" if recv else name, "method" if recv else "func", line, end, _sig(lines[line - 1]),
                        recv or "", calls=_calls(body), types=sorted(set(re.findall(r"\b([A-Z]\w*)\b", signature)) - {name})))
    in_group = [(g.end(), _paren_end(text, g.end() - 1)) for g in re.finditer(r"^type\s*\(", text, re.M)]
    for m in GO_TYPE.finditer(text):
        top = text[m.start():m.start() + 4] == "type"
        if not top and not any(a <= m.start() <= b for a, b in in_group):
            continue
        name, kind = m.group(1), m.group(2)
        open_at = m.end() - 1
        close_at = _block_end(text, open_at)
        inner = text[open_at + 1:close_at]
        line = at.of(m.start())
        extra: dict = {}
        if kind == "interface":
            extra["structural"] = True  # a Go interface is met by any type with its methods
            extra["methods"] = re.findall(r"^\s*(\w+)\s*(?:\[[^\]]*\])?\s*\(", inner, re.M)
            extra["embeds"] = re.findall(r"^\s*([A-Z][\w]*(?:\.\w+)?)\s*$", inner, re.M)
        else:
            extra["embeds"] = [e.split(".")[-1] for e in re.findall(r"^\s*\*?([A-Za-z][\w.]*)\s*(?:`[^`]*`)?\s*$", inner, re.M)]
            # field types, package-qualified or not: `store store.Store`, `dlq *DLQ`, `byID map[string]*Item`
            extra["types"] = sorted({t for t in re.findall(r"^\s*\w+(?:\s*,\s*\w+)*\s+[\[\]\*]*(?:map\[[^\]]*\])?[\[\]\*]*(?:[a-z]\w*\.)?([A-Z]\w*)", inner, re.M)})
        out.append(_sym(name, kind, line, at.of(close_at), _sig(lines[line - 1]), **extra))
    for m in GO_OTHER.finditer(text):
        line = at.of(m.start())
        out.append(_sym(m.group(1), "type", line, line, _sig(lines[line - 1])))
    # a struct's methods, for "implements"
    for s in out:
        if s["kind"] == "struct":
            s["methods"] = sorted({x["short"] for x in out if x["kind"] == "method" and x["container"] == s["name"]})
    return out


def _paren_end(text: str, open_at: int) -> int:
    depth = 0
    for k in range(open_at, len(text)):
        if text[k] == "(":
            depth += 1
        elif text[k] == ")":
            depth -= 1
            if depth == 0:
                return k
    return len(text) - 1


TS_FUNC = re.compile(r"^(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*(\w+)\s*(?:<[^>]*>)?\s*\(", re.M)
TS_ARROW = re.compile(r"^(?:export\s+)?(?:const|let|var)\s+(\w+)\s*(?::[^=\n]+)?=\s*(?:async\s+)?(?:\([^)]*\)|\w+)\s*(?::\s*[^=\n]+)?=>", re.M)
TS_CLASS = re.compile(r"^(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+(\w+)\s*(?:<[^{]*?>)?(?:\s+extends\s+([\w.]+)(?:<[^{]*?>)?)?(?:\s+implements\s+([\w.,\s<>]+?))?\s*\{", re.M)
TS_IFACE = re.compile(r"^(?:export\s+)?interface\s+(\w+)\s*(?:<[^{]*?>)?(?:\s+extends\s+([\w.,\s<>]+?))?\s*\{", re.M)
TS_TYPE = re.compile(r"^(?:export\s+)?type\s+(\w+)\b", re.M)
TS_METHOD = re.compile(r"^\s*(?:(?:public|private|protected|static|async|readonly|override|abstract|get|set)\s+)*(#?\w+)\s*(?:<[^>]*>)?\s*\(")


def parse_ts(src: str) -> List[dict]:
    text, lines = _mask(src, "ts"), src.splitlines()
    at = _Lines(text)
    depth_at, d = [], 0
    for k, c in enumerate(text):
        depth_at.append(d)
        if c == "{":
            d += 1
        elif c == "}":
            d -= 1
    depth = lambda off: depth_at[off] if off < len(depth_at) else 0
    out = []

    def body_after(off):
        k = text.find("{", off)
        return (k, _block_end(text, k)) if k >= 0 else (-1, -1)
    for m in TS_FUNC.finditer(text):
        if depth(m.start()):
            continue
        a, b = body_after(_paren_end(text, m.end() - 1))
        line = at.of(m.start())
        out.append(_sym(m.group(1), "func", line, at.of(b) if b >= 0 else line, _sig(lines[line - 1]),
                        calls=_calls(text[a:b] if a >= 0 else ""), types=sorted(set(re.findall(r"\b([A-Z]\w*)\b", text[m.start():a if a >= 0 else m.end()])))))
    for m in TS_ARROW.finditer(text):
        if depth(m.start()):
            continue
        arrow = m.end()
        rest = text[arrow:arrow + 3].lstrip()
        if rest.startswith("{"):
            a = text.find("{", arrow); b = _block_end(text, a)
        else:
            a, b = arrow, text.find("\n", arrow)
        line = at.of(m.start())
        out.append(_sym(m.group(1), "func", line, at.of(b), _sig(lines[line - 1]), calls=_calls(text[a:b]),
                        types=sorted(set(re.findall(r"\b([A-Z]\w*)\b", text[m.start():arrow])))))
    for m in TS_CLASS.finditer(text):
        if depth(m.start()):
            continue
        open_at = m.end() - 1
        close_at = _block_end(text, open_at)
        line = at.of(m.start())
        name = m.group(1)
        impl = [re.sub(r"<.*", "", x).strip() for x in (m.group(3) or "").split(",") if x.strip()]
        cls = _sym(name, "class", line, at.of(close_at), _sig(lines[line - 1]), bases=[m.group(2).split(".")[-1]] if m.group(2) else [],
                   implements=impl, methods=[])
        out.append(cls)
        inner_depth = depth(open_at) + 1
        pos = open_at + 1
        for raw in text[open_at + 1:close_at].split("\n"):
            start = pos
            pos += len(raw) + 1
            if depth(start) != inner_depth:
                continue
            field = re.match(r"^\s*(?:(?:private|public|protected|readonly|static)\s+)*#?\w+\??\s*:\s*([A-Z]\w*)", raw)
            if field:
                cls.setdefault("types", []).append(field.group(1))
            mm = TS_METHOD.match(raw)
            if not mm or mm.group(1) in NOT_CALLS:
                continue
            paren = start + raw.index("(", mm.start(1))
            a, b = body_after(_paren_end(text, paren))
            if a < 0 or a > close_at:
                continue
            mline = at.of(start)
            if mm.group(1) == "constructor":
                cls.setdefault("types", []).extend(re.findall(r"\b([A-Z]\w*)\b", text[paren:a]))
            cls["methods"].append(mm.group(1))
            out.append(_sym(f"{name}.{mm.group(1)}", "method", mline, at.of(b), _sig(lines[mline - 1]), name,
                            calls=_calls(text[a:b]), types=sorted(set(re.findall(r"\b([A-Z]\w*)\b", text[start:a])))))
    for m in TS_IFACE.finditer(text):
        if depth(m.start()):
            continue
        open_at = m.end() - 1
        close_at = _block_end(text, open_at)
        inner = text[open_at + 1:close_at]
        line = at.of(m.start())
        methods = re.findall(r"^\s*(\w+)\??\s*(?:<[^>]*>)?\s*\(", inner, re.M) + re.findall(r"^\s*(\w+)\??\s*:\s*(?:<[^>]*>)?\s*\(", inner, re.M)
        out.append(_sym(m.group(1), "interface", line, at.of(close_at), _sig(lines[line - 1]), methods=methods,
                        bases=[re.sub(r"<.*", "", x).strip() for x in (m.group(2) or "").split(",") if x.strip()]))
    for m in TS_TYPE.finditer(text):
        if depth(m.start()):
            continue
        line = at.of(m.start())
        out.append(_sym(m.group(1), "type", line, line, _sig(lines[line - 1])))
    return out


def parse_file(path: str) -> List[dict]:
    lang = LANG.get(os.path.splitext(path)[1].lower())
    if not lang:
        return []
    with open(path, encoding="utf-8", errors="replace") as handle:
        src = handle.read()
    syms = {"python": parse_python, "go": parse_go, "ts": parse_ts}[lang](src)
    return sorted(syms, key=lambda s: s["line"])


# ---------------------------------------------------------------- the project

def _read(path, default):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(tmp, path)


def project_root(start=None):
    current = os.path.realpath(start or os.getcwd())
    while True:
        if os.path.isfile(os.path.join(current, ".code-village", "project.json")):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            raise AnatomyError("no .code-village/project.json above this folder: run /village:init")
        current = parent


class Project:
    def __init__(self, root: str, anatomy: Optional[str]):
        self.root = root
        self.repos = [r for r in _read(os.path.join(root, ".code-village", "project.json"), {}).get("repos", []) if isinstance(r, dict)]
        path = anatomy or ".code-village/anatomy.json"
        self.path = path if os.path.isabs(path) else os.path.join(root, path)
        self.data = _read(self.path, {})
        self.data.setdefault("symbols", [])
        self.data.setdefault("edges", [])

    def repo(self, name: str) -> Tuple[str, str]:
        if not self.repos:
            return "", self.root
        if not name:
            if len(self.repos) > 1:
                raise AnatomyError(f"several repos: say which with --repo ({', '.join(r.get('name', '?') for r in self.repos)})")
            r = self.repos[0]
        else:
            r = next((x for x in self.repos if x.get("name") == name), None)
            if not r:
                raise AnatomyError(f"repo '{name}' is not in .code-village/project.json")
        return r.get("name", ""), os.path.realpath(os.path.join(self.root, os.path.expanduser(r.get("path", "."))))

    def file(self, repo_path: str, rel: str) -> str:
        full = os.path.realpath(os.path.join(repo_path, rel))
        if not (full == repo_path or full.startswith(repo_path + os.sep)):
            raise AnatomyError(f"{rel} is outside the repo")
        if not os.path.isfile(full):
            raise AnatomyError(f"no such file: {rel}")
        return full

    def save(self):
        _write(self.path, self.data)

    def find(self, ref: str) -> dict:
        hits = [s for s in self.data["symbols"] if s["id"] == ref or f"{s['file']}:{s['name']}" == ref or s["name"] == ref]
        if len(hits) != 1:
            raise AnatomyError(f"{'no symbol' if not hits else 'several symbols'} for '{ref}': use path:Name ({'; '.join(s['id'] for s in hits[:4])})")
        return hits[0]


def scan(p: Project, paths, repo="") -> str:
    name, repo_path = p.repo(repo)
    lines, files = [], []
    for rel in paths:
        full = os.path.realpath(os.path.join(repo_path, rel))
        if os.path.isdir(full):
            for d, subdirs, names in os.walk(full):
                subdirs[:] = sorted(x for x in subdirs if x not in SKIP_DIRS)
                files += [os.path.join(d, f) for f in sorted(names) if os.path.splitext(f)[1].lower() in LANG]
        elif os.path.isfile(full):
            files.append(full)
        else:
            raise AnatomyError(f"no such file or folder: {rel}")
    for full in files[:200]:
        rel = os.path.relpath(full, repo_path).replace(os.sep, "/")
        try:
            syms = parse_file(full)
        except AnatomyError as exc:
            lines.append(f"{rel}: {exc}"); continue
        if not syms:
            continue
        lines.append(f"{rel}  ({LANG[os.path.splitext(full)[1].lower()]})")
        for s in syms:
            more = f"   methods: {', '.join(s.get('methods', []))}" if s["kind"] in ("interface", "struct", "class") and s.get("methods") else ""
            lines.append(f"  {s['kind']:<9} {s['name']:<34} {s['line']}-{s['end']}{more}")
    if len(files) > 200:
        lines.append(f"... and {len(files) - 200} more files: scan a narrower folder")
    return "\n".join(lines) or "no symbols found (supported: .py, .go, .ts/.tsx/.js/.jsx)"


def _changed_lines(p: Project, repo_name: str, repo_path: str, rel: str, diff_base: str) -> Optional[List[Tuple[int, int]]]:
    """Added line ranges in this file: from the explained commits, or since --diff-base."""
    args = None
    sel = _read(os.path.join(os.path.dirname(p.path), "selection.json"), {})
    if sel and sel.get("kind") not in ("author", "pr", "range"):
        return None  # a folder or a flow, explained as it is today: nothing is new
    if sel:
        parts = sel.get("parts") or ([sel] if sel.get("base") else [])
        part = next((x for x in parts if x.get("repo") in (repo_name, None, "") or len(parts) == 1), None)
        if part and part.get("base") and part.get("head"):
            args = ["diff", "-U0", part["base"], part["head"], "--", rel]
    elif diff_base:
        if not re.fullmatch(r"[\w./~^@-]{1,120}", diff_base):
            raise AnatomyError("--diff-base must be a branch, tag or commit")
        args = ["diff", "-U0", diff_base, "--", rel]
    if not args:
        return None
    try:
        out = subprocess.run(["git", "-C", repo_path, *args], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    ranges = []
    for m in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", out, re.M):
        start, count = int(m.group(1)), int(m.group(2) or 1)
        if count:
            ranges.append((start, start + count - 1))
    return ranges


def _status(sym: dict, ranges) -> str:
    if not ranges:
        return ""
    lines = set(range(sym["line"], sym["end"] + 1))
    touched = {n for a, b in ranges for n in range(a, b + 1)} & lines
    if not touched:
        return ""
    return "new" if touched == lines else "changed"


def add(p: Project, refs, repo="", node="", note="", diff_base="", line=0, kind="") -> str:
    name, repo_path = p.repo(repo)
    if diff_base:
        p.data["diff_base"] = diff_base
    diff_base = diff_base or p.data.get("diff_base", "")
    added = []
    for ref in refs:
        if ":" not in ref:
            raise AnatomyError(f"'{ref}': write path:Name, path:Type.Method or path:*")
        rel, want = ref.rsplit(":", 1)
        rel = rel.replace("\\", "/")
        full = p.file(repo_path, rel)
        if line:
            if kind not in KINDS:
                raise AnatomyError(f"--line needs --kind, one of {', '.join(KINDS)}")
            with open(full, encoding="utf-8", errors="replace") as handle:
                text = handle.read().splitlines()
            if not (1 <= line <= len(text)) or want.split(".")[-1] not in text[line - 1]:
                raise AnatomyError(f"{rel}:{line} does not mention {want}")
            syms = [_sym(want, kind, line, line, _sig(text[line - 1]), want.rsplit(".", 1)[0] if "." in want else "")]
        else:
            found = parse_file(full)
            if not found and os.path.splitext(rel)[1].lower() not in LANG:
                raise AnatomyError(f"no parser for {os.path.splitext(rel)[1] or 'this file'}: add it with --line N --kind K")
            syms = found[:15] if want == "*" else [s for s in found if s["name"] == want or (s["short"] == want and "." not in want)]
            if not syms:
                close = [s["name"] for s in found if want.lower() in s["name"].lower()][:5]
                raise AnatomyError(f"{want} is not defined in {rel}" + (f" (did you mean: {', '.join(close)}?)" if close else ""))
            if len(syms) > 1 and want != "*":
                raise AnatomyError(f"{want} is ambiguous in {rel}: {', '.join(s['name'] for s in syms)}")
        ranges = _changed_lines(p, name, repo_path, rel, diff_base)
        for s in syms:
            sid = f"{name + ':' if name else ''}{rel}:{s['name']}"
            entry = {"id": sid, "repo": name, "file": rel, **s, "node": node or None, "note": note or None, "status": _status(s, ranges)}
            existing = next((x for x in p.data["symbols"] if x["id"] == sid), None)
            if existing:
                existing.update({k: v for k, v in entry.items() if v or k in ("line", "end", "status")})
            else:
                p.data["symbols"].append(entry)
            added.append(sid + (f" [{entry['status']}]" if entry["status"] else ""))
    if len(p.data["symbols"]) > MAX_SYMBOLS:
        raise AnatomyError(f"more than {MAX_SYMBOLS} symbols: keep the ones that explain how it works")
    p.save()
    return "added " + ", ".join(added)


def _edge(p: Project, a: dict, b: dict, kind: str, label="", line=0) -> bool:
    if a["id"] == b["id"]:
        return False
    for e in p.data["edges"]:
        if e["from"] == a["id"] and e["to"] == b["id"] and e["kind"] == kind:
            return False
    p.data["edges"].append({"from": a["id"], "to": b["id"], "kind": kind, "label": label or None, "line": line or None})
    return True


def _call_line(p: Project, caller: dict, names) -> int:
    """The first line inside the caller that calls one of these names."""
    try:
        _, repo_path = p.repo(caller.get("repo", ""))
        with open(os.path.join(repo_path, caller["file"]), encoding="utf-8", errors="replace") as handle:
            text = handle.read().splitlines()
    except (OSError, AnatomyError):
        return 0
    for n in range(caller["line"], min(caller["end"], len(text)) + 1):
        if any(re.search(rf"\b{re.escape(x)}\s*\(", text[n - 1]) for x in names):
            return n
    return 0


def link(p: Project, src: str, dst: str, kind: str, label="", line=0, force=False) -> str:
    if kind not in EDGE_KINDS:
        raise AnatomyError(f"--kind must be one of {', '.join(EDGE_KINDS)}")
    a, b = p.find(src), p.find(dst)
    if label and len(label) > 30:
        raise AnatomyError("--label is at most 30 characters")
    if kind == "calls" and not force:
        names = b.get("methods", []) if b["kind"] in ("interface", "struct", "class") else [b["short"]]
        hit = [n for n in names if n in a.get("calls", [])]
        if not hit:
            raise AnatomyError(f"{a['name']} does not call {b['name']} in {a['file']}:{a['line']}-{a['end']}. If it does through a "
                               "variable or a callback, add --force --line N with the line of the call")
        label = label or (f"{hit[0]}()" if b["kind"] in ("interface", "struct", "class") else "")
        line = line or _call_line(p, a, hit)
    if kind == "implements" and b["kind"] != "interface" and not force:
        raise AnatomyError(f"{b['name']} is a {b['kind']}, not an interface: use --kind inherits or uses")
    _edge(p, a, b, kind, label, line)
    p.save()
    return f"{a['name']} {kind} {b['name']}"


def auto(p: Project) -> str:
    syms = p.data["symbols"]
    by_short: Dict[str, List[dict]] = {}
    for s in syms:
        by_short.setdefault(s["short"], []).append(s)
    types = {s["name"]: s for s in syms if s["kind"] in ("interface", "struct", "class", "type")}
    added = []
    for s in syms:
        if s["kind"] in ("func", "method"):
            for name in s.get("calls", []):
                targets = [t for t in by_short.get(name, []) if t["kind"] in ("func", "method") and t["id"] != s["id"]]
                same_dir = [t for t in targets if os.path.dirname(t["file"]) == os.path.dirname(s["file"]) and t["repo"] == s["repo"]]
                via = [t for t in syms if t["kind"] == "interface" and name in t.get("methods", [])]
                # evidence: the caller, or the struct/class it belongs to, holds a value of that interface type
                owner = types.get(s.get("container") or "", {})
                held = set(s.get("types", [])) | set(owner.get("types", []))
                through = [t for t in via if t["name"] in held]
                own = [t for t in same_dir if t.get("container") == s.get("container")]
                pick = through or own or same_dir or (targets if len(targets) == 1 else []) or via
                for t in pick[:1]:
                    if _edge(p, s, t, "calls", f"{name}()" if t["kind"] == "interface" else "", _call_line(p, s, [name])):
                        added.append(f"{s['name']} calls {t['name']}")
            for tname in s.get("types", []):
                t = types.get(tname)
                if t and t["id"] != s["id"] and t["name"] != s.get("container"):
                    if not any(e["from"] == s["id"] and e["to"] == t["id"] for e in p.data["edges"]) and _edge(p, s, t, "uses"):
                        added.append(f"{s['name']} uses {t['name']}")
        if s["kind"] in ("struct", "class"):
            have = set(s.get("methods", [])) | (_go_methods(p, s) if s["file"].endswith(".go") else set())
            for t in syms:
                if t["kind"] != "interface" or t["id"] == s["id"]:
                    continue
                need = set(t.get("methods", []))
                declared = t["name"] in s.get("implements", []) or t["name"] in s.get("bases", [])
                # Go interfaces and Python Protocols are met by shape, without being named
                if declared or (need and need <= have and t.get("structural")):
                    if _edge(p, s, t, "implements"):
                        added.append(f"{s['name']} implements {t['name']}")
            for base in s.get("bases", []):
                t = types.get(base)
                if t and t["kind"] != "interface" and _edge(p, s, t, "inherits"):
                    added.append(f"{s['name']} inherits {t['name']}")
            for emb in s.get("embeds", []):
                t = types.get(emb)
                if t and _edge(p, s, t, "embeds"):
                    added.append(f"{s['name']} embeds {t['name']}")
            for tname in s.get("types", []):
                t = types.get(tname)
                if t and t["id"] != s["id"] and not any(e["from"] == s["id"] and e["to"] == t["id"] for e in p.data["edges"]):
                    if _edge(p, s, t, "uses"):
                        added.append(f"{s['name']} uses {t['name']}")
    p.save()
    return "\n".join(added) if added else "no new edges"


def _go_methods(p: Project, struct: dict) -> set:
    """Methods of a Go struct declared anywhere in its package (its folder)."""
    try:
        _, repo_path = p.repo(struct.get("repo", ""))
    except AnatomyError:
        return set()
    folder = os.path.join(repo_path, os.path.dirname(struct["file"]))
    found = set()
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if name.endswith(".go"):
            try:
                found |= {x["short"] for x in parse_file(os.path.join(folder, name)) if x["kind"] == "method" and x["container"] == struct["name"]}
            except (AnatomyError, OSError):
                pass
    return found


def service(p: Project, name: str, evidence: str, match="", what="service", repo="", node="", note="") -> str:
    """Something outside the code (a broker, a stream, a database), backed by the line that uses it."""
    if not name or len(name) > 40:
        raise AnatomyError("NAME: 1 to 40 characters, e.g. \"NATS server\" or \"stream ORDERS\"")
    if what not in SERVICE_WHAT:
        raise AnatomyError(f"--what must be one of {', '.join(SERVICE_WHAT)}")
    if ":" not in evidence:
        raise AnatomyError("--evidence path:LINE, the line of code that connects to it, creates it or uses it")
    rel, _, line_text = evidence.rpartition(":")
    if not line_text.isdigit():
        raise AnatomyError("--evidence path:LINE, with a line number")
    repo_name, repo_path = p.repo(repo)
    full = p.file(repo_path, rel)
    with open(full, encoding="utf-8", errors="replace") as handle:
        text = handle.read().splitlines()
    line = int(line_text)
    token = (match or name).strip()
    if not (1 <= line <= len(text)) or token.lower() not in text[line - 1].lower():
        raise AnatomyError(f"{rel}:{line} does not mention '{token}': a service comes into the anatomy only where the code uses it "
                           "(give --match with a word from that line, such as the subject, stream or URL variable)")
    sid = f"{repo_name + ':' if repo_name else ''}service:{name}"
    entry = {"id": sid, "repo": repo_name, "file": rel, "name": name, "short": name, "kind": "service", "what": what, "match": token,
             "line": line, "end": line, "signature": text[line - 1].strip()[:140], "container": "", "node": node or None,
             "note": note or None, "status": ""}
    existing = next((x for x in p.data["symbols"] if x["id"] == sid), None)
    if existing:
        existing.update(entry)
    else:
        p.data["symbols"].append(entry)
    p.save()
    return f"service {name}: {rel}:{line}"


def _run(p: Project, run_id: str) -> dict:
    run = next((r for r in p.data.get("runs", []) if r["id"] == run_id), None)
    if not run:
        raise AnatomyError(f"no run '{run_id}': start it with run {run_id} --title ...")
    return run


def start_run(p: Project, run_id: str, title: str) -> str:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", run_id or ""):
        raise AnatomyError("run ID: lowercase letters, digits and dashes")
    if not title or len(title) > 80:
        raise AnatomyError("--title: 1 to 80 characters, the case it plays (e.g. \"An order is reserved\")")
    runs = [r for r in p.data.setdefault("runs", []) if r["id"] != run_id]
    if len(runs) >= MAX_RUNS:
        raise AnatomyError(f"at most {MAX_RUNS} runs")
    runs.append({"id": run_id, "title": title, "steps": []})
    p.data["runs"] = runs
    p.save()
    return f"run {run_id}: {title}"


def _has_edge(p: Project, a: str, b: str, kinds=("calls",)) -> bool:
    return any(e["from"] == a and e["to"] == b and e["kind"] in kinds for e in p.data["edges"])


def check_step(p: Project, step: dict) -> Optional[str]:
    """Why this step does not match the code, or None."""
    ids = {s["id"]: s for s in p.data["symbols"]}
    at, to, kind = ids.get(step.get("at")), ids.get(step.get("to")) if step.get("to") else None, step.get("kind")
    if kind not in STEP_KINDS:
        return f"kind must be one of {', '.join(STEP_KINDS)}"
    if not at:
        return f"'{step.get('at')}' is not in the anatomy: only symbols and services that exist in the code can take part"
    if step.get("to") and not to:
        return f"'{step.get('to')}' is not in the anatomy: do not add what the code does not have; end with a stop step instead"
    line = step.get("line")
    if line and at["kind"] != "service" and not (at["line"] <= line <= at["end"]):
        return f"line {line} is outside {at['name']} ({at['file']}:{at['line']}-{at['end']})"
    if kind in ("call", "return", "send", "receive") and not to:
        return f"a {kind} step needs --to"
    if kind in ("start", "do", "stop") and to:
        return f"a {kind} step happens in one place: leave out --to"
    if kind == "call" and to["kind"] != "service" and not _has_edge(p, at["id"], to["id"]):
        return f"{at['name']} does not call {to['name']} in the anatomy: link it first (link checks the code)"
    if kind == "return" and not _has_edge(p, to["id"], at["id"]):
        return f"{at['name']} returns to {to['name']}, but {to['name']} does not call it in the anatomy"
    if kind in ("send", "receive") and "service" not in (at["kind"], to["kind"]) and not _has_edge(p, at["id"], to["id"], EDGE_KINDS) \
            and not _has_edge(p, to["id"], at["id"], EDGE_KINDS):
        return f"a message between {at['name']} and {to['name']} goes through something: name the service (broker, stream…) it passes"
    if not step.get("text") or len(step["text"]) > 200:
        return "--text: 1 to 200 characters, what happens in plain words"
    if step.get("carries") and len(step["carries"]) > 60:
        return "--carries: at most 60 characters"
    return None


def add_step(p: Project, run_id: str, at: str, kind: str, text: str, to="", line=0, carries="") -> str:
    run = _run(p, run_id)
    if len(run["steps"]) >= MAX_STEPS:
        raise AnatomyError(f"at most {MAX_STEPS} steps in a run")
    try:
        a = p.find(at)
        b = p.find(to) if to else None
    except AnatomyError as exc:
        raise AnatomyError(f"{exc}. Only what exists in the code can take part: if the code has no such part, "
                           "do not add one; end the run with a stop step that says what is missing")
    step = {"at": a["id"], "to": b["id"] if b else None, "kind": kind, "text": text.strip(), "line": line or None, "carries": carries.strip() or None}
    if kind == "call" and not line and b:
        names = b.get("methods", []) if b["kind"] in ("interface", "struct", "class") else [b["short"]]
        step["line"] = _call_line(p, a, names) or None
    problem = check_step(p, step)
    if problem:
        raise AnatomyError(problem)
    if run["steps"] and run["steps"][-1]["kind"] == "stop":
        raise AnatomyError("this run already stopped: a stop step is the last one")
    run["steps"].append(step)
    p.save()
    return f"{run_id} step {len(run['steps'])}: {kind} {a['name']}" + (f" -> {b['name']}" if b else "")


def unlink(p: Project, src: str, dst: str) -> str:
    a, b = p.find(src), p.find(dst)
    before = len(p.data["edges"])
    p.data["edges"] = [e for e in p.data["edges"] if not (e["from"] == a["id"] and e["to"] == b["id"])]
    p.save()
    return f"removed {before - len(p.data['edges'])} edge(s)"


def remove(p: Project, ref: str) -> str:
    s = p.find(ref)
    p.data["symbols"] = [x for x in p.data["symbols"] if x["id"] != s["id"]]
    p.data["edges"] = [e for e in p.data["edges"] if s["id"] not in (e["from"], e["to"])]
    for run in p.data.get("runs", []):
        run["steps"] = [x for x in run["steps"] if s["id"] not in (x.get("at"), x.get("to"))]
    p.save()
    return f"removed {s['id']}"


def note(p: Project, ref: str, text: str) -> str:
    if not text or len(text) > 300:
        raise AnatomyError("--text: 1 to 300 characters")
    p.find(ref)["note"] = text.strip()
    p.save()
    return "noted"


def validate(p: Project) -> List[str]:
    problems, ids = [], set()
    for s in p.data["symbols"]:
        ids.add(s["id"])
        try:
            _, repo_path = p.repo(s.get("repo", ""))
            full = p.file(repo_path, s["file"])
        except AnatomyError as exc:
            problems.append(f"{s['id']}: {exc}"); continue
        with open(full, encoding="utf-8", errors="replace") as handle:
            text = handle.read().splitlines()
        if s["kind"] == "service":
            if not (1 <= s["line"] <= len(text)) or str(s.get("match", s["name"])).lower() not in text[s["line"] - 1].lower():
                problems.append(f"{s['id']}: {s['file']}:{s['line']} no longer mentions {s.get('match', s['name'])} (add the service again)")
        elif not (1 <= s["line"] <= len(text)) or s["short"].lstrip("#") not in text[s["line"] - 1]:
            problems.append(f"{s['id']}: line {s['line']} no longer defines {s['short']} (add it again to refresh)")
        if s.get("node") is not None and not isinstance(s.get("node"), str):
            problems.append(f"{s['id']}: node must be a map node id")
    for e in p.data["edges"]:
        if e["from"] not in ids or e["to"] not in ids:
            problems.append(f"edge {e['from']} -> {e['to']}: an end is missing")
        if e["kind"] not in EDGE_KINDS:
            problems.append(f"edge {e['from']} -> {e['to']}: unknown kind {e['kind']}")
    if len(p.data["symbols"]) > MAX_SYMBOLS:
        problems.append(f"more than {MAX_SYMBOLS} symbols")
    for run in p.data.get("runs", []):
        if not run.get("steps"):
            problems.append(f"run {run['id']}: no steps")
        for i, step in enumerate(run.get("steps", []), 1):
            problem = check_step(p, step)
            if problem:
                problems.append(f"run {run['id']} step {i}: {problem}")
    return problems


def show(p: Project) -> str:
    out = []
    for s in sorted(p.data["symbols"], key=lambda x: (x["repo"], x["file"], x["line"])):
        out.append(f"{s['kind']:<9} {s['file']}:{s['line']} {s['name']}" + (f" [{s['status']}]" if s.get("status") else "") + (f" (node {s['node']})" if s.get("node") else ""))
    out += [f"  {e['from'].split(':')[-1]} --{e['kind']}--> {e['to'].split(':')[-1]}" + (f" ({e['label']})" if e.get("label") else "") for e in p.data["edges"]]
    return "\n".join(out) or "empty"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", default=None)
    parser.add_argument("--anatomy", default=None, help="the anatomy file (default .code-village/anatomy.json)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan"); s.add_argument("paths", nargs="+"); s.add_argument("--repo", default="")
    s = sub.add_parser("add"); s.add_argument("refs", nargs="+"); s.add_argument("--repo", default=""); s.add_argument("--node", default="")
    s.add_argument("--note", default=""); s.add_argument("--diff-base", default=""); s.add_argument("--line", type=int, default=0)
    s.add_argument("--kind", default="")
    s = sub.add_parser("link"); s.add_argument("src"); s.add_argument("dst"); s.add_argument("--kind", required=True)
    s.add_argument("--label", default=""); s.add_argument("--line", type=int, default=0); s.add_argument("--force", action="store_true")
    sub.add_parser("auto")
    s = sub.add_parser("unlink"); s.add_argument("src"); s.add_argument("dst")
    s = sub.add_parser("remove"); s.add_argument("ref")
    s = sub.add_parser("note"); s.add_argument("ref"); s.add_argument("--text", required=True)
    sub.add_parser("validate")
    sub.add_parser("show")
    s = sub.add_parser("service"); s.add_argument("name"); s.add_argument("--evidence", required=True); s.add_argument("--match", default="")
    s.add_argument("--what", default="service"); s.add_argument("--repo", default=""); s.add_argument("--node", default=""); s.add_argument("--note", default="")
    s = sub.add_parser("run"); s.add_argument("id"); s.add_argument("--title", required=True)
    s = sub.add_parser("step"); s.add_argument("run"); s.add_argument("--at", required=True); s.add_argument("--kind", required=True, choices=STEP_KINDS)
    s.add_argument("--text", required=True); s.add_argument("--to", default=""); s.add_argument("--line", type=int, default=0); s.add_argument("--carries", default="")
    a = parser.parse_args(argv)
    try:
        p = Project(project_root(a.dir), a.anatomy)
        if a.cmd == "scan":
            print(scan(p, a.paths, a.repo))
        elif a.cmd == "add":
            print(add(p, a.refs, a.repo, a.node, a.note, a.diff_base, a.line, a.kind))
        elif a.cmd == "link":
            print(link(p, a.src, a.dst, a.kind, a.label, a.line, a.force))
        elif a.cmd == "auto":
            print(auto(p))
        elif a.cmd == "unlink":
            print(unlink(p, a.src, a.dst))
        elif a.cmd == "remove":
            print(remove(p, a.ref))
        elif a.cmd == "note":
            print(note(p, a.ref, a.text))
        elif a.cmd == "validate":
            problems = validate(p)
            print("\n".join(problems) if problems else "OK")
            return 1 if problems else 0
        elif a.cmd == "show":
            print(show(p))
        elif a.cmd == "service":
            print(service(p, a.name, a.evidence, a.match, a.what, a.repo, a.node, a.note))
        elif a.cmd == "run":
            print(start_run(p, a.id, a.title))
        elif a.cmd == "step":
            print(add_step(p, a.run, a.at, a.kind, a.text, a.to, a.line, a.carries))
    except AnatomyError as exc:
        print(f"anatomy: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
