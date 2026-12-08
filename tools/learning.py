#!/usr/bin/env python3
"""Coding rules the human did not know yet, saved for quizzes later.

When the human proposes their own idea at the plan gate, the planner reviews it.
Where the idea shows a gap (a race it misses, a side effect done too early), the
planner records the rule here in plain words. A future quiz reads this file;
nothing else depends on it.

Stored as JSON Lines in .code-village/learning.jsonl (one rule per line), so
every project keeps its own and a later tool can gather them all.

    learning.py add --concept "atomic writes" --rule "..." --why "..." [--example "..."] [--idea "..."] [--source idea-review]
    learning.py list
    learning.py validate

Optional --dir <project root>; default: the nearest folder holding .code-village/.
"""

import argparse
import datetime as _dt
import json
import os
import re
import sys

FILE = "learning.jsonl"
LIMITS = {"concept": 30, "rule": 120, "why": 220, "example": 220, "idea": 200}
SOURCES = ("idea-review", "review", "question")
MAX_ENTRIES = 500


class LearningError(ValueError):
    pass


def find_dir(start=None):
    current = os.path.realpath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    while True:
        if os.path.isdir(os.path.join(current, ".code-village")):
            return os.path.join(current, ".code-village")
        parent = os.path.dirname(current)
        if parent == current:
            raise LearningError("no .code-village folder here or above: run /village:init first")
        current = parent


def load(rec):
    path = os.path.join(rec, FILE)
    if not os.path.isfile(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                raise LearningError(f"{FILE} line {n} is not valid JSON")
    return out


def _clean(text):
    return re.sub(r"\s+", " ", (text or "").strip())


def _key(entry):
    return (entry["concept"].lower(), re.sub(r"[^a-z0-9]+", " ", entry["rule"].lower()).strip())


def check(entry):
    problems = []
    for field, limit in LIMITS.items():
        value = entry.get(field) or ""
        if field in ("concept", "rule", "why") and not value:
            problems.append(f"{field} is required")
        if len(value) > limit:
            problems.append(f"{field} is {len(value)} characters; keep it under {limit} so it stays quick to read")
    if entry.get("concept") and len(entry["concept"].split()) > 3:
        problems.append("concept: at most 3 words, like 'atomic writes'")
    if entry.get("source") not in SOURCES:
        problems.append(f"source must be one of {', '.join(SOURCES)}")
    return problems


def add(rec, concept, rule, why, example="", idea="", source="idea-review", task=""):
    entry = {"concept": _clean(concept), "rule": _clean(rule), "why": _clean(why), "example": _clean(example),
             "idea": _clean(idea), "source": source, "task": _clean(task)}
    problems = check(entry)
    if problems:
        raise LearningError("; ".join(problems))
    entries = load(rec)
    for old in entries:
        if _key(old) == _key(entry):
            old["seen"] = int(old.get("seen", 1)) + 1
            old["last_seen"] = _dt.date.today().isoformat()
            _save(rec, entries)
            return old, False
    if len(entries) >= MAX_ENTRIES:
        raise LearningError(f"{FILE} already holds {MAX_ENTRIES} rules")
    entry.update({"id": f"K{len(entries) + 1}", "added": _dt.date.today().isoformat(), "seen": 1})
    entries.append(entry)
    _save(rec, entries)
    return entry, True


def _save(rec, entries):
    path = os.path.join(rec, FILE)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", help="project root (default: nearest folder with .code-village/)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="record one rule")
    a.add_argument("--concept", required=True)
    a.add_argument("--rule", required=True)
    a.add_argument("--why", required=True)
    a.add_argument("--example", default="")
    a.add_argument("--idea", default="", help="the part of the human's idea that showed the gap")
    a.add_argument("--source", default="idea-review", choices=SOURCES)
    a.add_argument("--task", default="")
    sub.add_parser("list", help="show the saved rules")
    sub.add_parser("validate", help="check every saved rule")
    args = ap.parse_args(argv)
    try:
        rec = os.path.join(args.dir, ".code-village") if args.dir else find_dir()
        if args.cmd == "add":
            task = args.task
            if not task:
                try:
                    with open(os.path.join(rec, "state.json"), encoding="utf-8") as f:
                        task = json.load(f).get("task") or ""
                except (OSError, ValueError):
                    task = ""
            entry, new = add(rec, args.concept, args.rule, args.why, args.example, args.idea, args.source, task)
            print(f"{'added' if new else 'already saved, seen again'}: {entry['id']} {entry['concept']}: {entry['rule']}")
        elif args.cmd == "list":
            entries = load(rec)
            if not entries:
                print("No rules saved yet.")
            for e in entries:
                print(f"{e['id']} [{e['concept']}] {e['rule']} (seen {e.get('seen', 1)}x)")
        else:
            bad = [(e.get("id", "?"), p) for e in load(rec) for p in check(e)]
            for ident, problem in bad:
                print(f"{ident}: {problem}")
            print("OK" if not bad else f"{len(bad)} problem(s)")
            return 1 if bad else 0
    except LearningError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
