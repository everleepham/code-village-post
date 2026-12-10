#!/usr/bin/env python3
"""Records for /village:explain: explain a part of the codebase without changing it.

Each explanation lives in .code-village/explain/<slug>/:
  selection.json  what is being explained: the commits (by a person, a PR, a range) or paths
  map.json        its own code map (edit it with tools/map.py --map .code-village/explain/<slug>/map.json)
  domain.json     the domain panel: what the technology is, and which of its features the code uses
  notes.json      one plain note per map node, shown when the human clicks the node
  explanation.md  the written explanation (by the explainer)

    explain.py start <slug> --request "<the human's words>"       marks the session active (read-only mode)
    explain.py select <slug> [--author NAME] [--since "30 days ago"] [--pr N] [--range A..B] [--path P ...] [--repo NAME]
    explain.py domain <slug> --topic "NATS JetStream" --what "<plain explanation>" [--link "Title|https://..."]
    explain.py feature <slug> --id durable-consumers --name "Durable consumers" --plain "<plain>" [--nodes a,b] [--focus]
    explain.py note <slug> --node <map node id> --text "<plain note>" [--features id,id]
    explain.py finish <slug>                                        ends read-only mode
    explain.py list | validate <slug>

Optional --dir <project root>; default: the nearest folder holding .code-village/.
"""

import argparse
import datetime as _dt
import json
import os
import re
import subprocess
import sys

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
FEATURE_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
LIMITS = {"request": 300, "topic": 40, "what": 700, "name": 40, "plain": 260, "text": 400, "link": 300}
MAX_COMMITS = 200
MAX_FEATURES = 12


class ExplainError(ValueError):
    pass


def find_root(start=None):
    current = os.path.realpath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    while True:
        if os.path.isdir(os.path.join(current, ".code-village")):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            raise ExplainError("no .code-village folder here or above: run /village:init first")
        current = parent


def folder(root, slug):
    if not SLUG.match(slug or ""):
        raise ExplainError("slug: lowercase letters, digits and dashes, like 'alice-dlq'")
    return os.path.join(root, ".code-village", "explain", slug)


def _read(path, default):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _limit(field, value):
    value = re.sub(r"\s+", " ", (value or "").strip())
    if len(value) > LIMITS[field]:
        raise ExplainError(f"{field} is {len(value)} characters; keep it under {LIMITS[field]} so it stays quick to read")
    return value


def _repos(root):
    project = _read(os.path.join(root, ".code-village", "project.json"), {})
    repos = [r for r in project.get("repos", []) if isinstance(r, dict)]
    return repos or [{"name": os.path.basename(root), "path": "."}]


def _git(repo_path, *args):
    out = subprocess.run(["git", "-C", repo_path, *args], capture_output=True, text=True, timeout=30)
    if out.returncode != 0:
        raise ExplainError(f"git {' '.join(args[:2])} failed: {out.stderr.strip()[:200]}")
    return out.stdout


# --------------------------------------------------------------------------- commands
def start(root, slug, request):
    path = folder(root, slug)
    os.makedirs(path, exist_ok=True)
    sel = _read(os.path.join(path, "selection.json"), {})
    sel.update({"slug": slug, "request": _limit("request", request), "created": sel.get("created") or _dt.datetime.now().isoformat(timespec="minutes")})
    _write(os.path.join(path, "selection.json"), sel)
    with open(os.path.join(root, ".code-village", "explain", "ACTIVE"), "w", encoding="utf-8") as handle:
        handle.write(slug)
    return f"explaining {slug}: read-only mode is on (nothing outside .code-village/ can change until 'finish')"


def select(root, slug, author="", since="", pr="", rng="", paths=(), repo_name=""):
    path = folder(root, slug)
    repos = _repos(root)
    repo = next((r for r in repos if r.get("name") == repo_name), repos[0]) if repo_name else repos[0]
    repo_path = os.path.realpath(os.path.join(root, os.path.expanduser(repo.get("path", "."))))
    args = ["log", "--no-merges", f"--max-count={MAX_COMMITS}", "--format=%H%x1f%h%x1f%an%x1f%ae%x1f%ad%x1f%s", "--date=short"]
    who, kind = "", "paths"
    if pr:
        # a GitHub pull request fetched locally as pr/<n> (see the skill), or its merge commit's second parent
        ref = f"refs/village/pr-{int(pr)}"
        base = _git(repo_path, "merge-base", "HEAD", ref).strip()
        args.append(f"{base}..{ref}")
        kind, who = "pr", f"PR #{int(pr)}"
    elif rng:
        if not re.fullmatch(r"[\w./~^@-]+\.\.[\w./~^@-]+", rng):
            raise ExplainError("range must look like A..B")
        args.append(rng)
        kind, who = "range", rng
    if author:
        pattern = author.lstrip("@")
        if not re.fullmatch(r"[\w .@+-]{1,80}", pattern):
            raise ExplainError("author: a name, an email or a GitHub login")
        args += ["--regexp-ignore-case", "--fixed-strings", f"--author={pattern}"]
        kind, who = ("author" if kind == "paths" else kind), (who or author)
        if since:
            args.append(f"--since={since}")
    elif since:
        args.append(f"--since={since}")
    if paths:
        args += ["--"] + list(paths)
    rows = [line.split("\x1f") for line in _git(repo_path, *args).splitlines() if line.strip()]
    commits = [{"sha": r[0], "short": r[1], "author": r[2], "email": r[3], "date": r[4], "subject": r[5][:200]} for r in rows if len(r) == 6]
    if author and kind == "author" and commits:
        # the names git knows them by read better in the legend than the login that found them
        who = ", ".join(sorted({c["author"] for c in commits})[:3])
    if not commits and kind != "paths":
        raise ExplainError("no commits match: check the name (git log uses the author's name or email, not always the GitHub login) or widen --since")
    files = {}
    if commits:
        oldest, newest = commits[-1]["sha"], commits[0]["sha"]
        parent = _git(repo_path, "rev-list", "--parents", "-n", "1", oldest).split()
        base = parent[1] if len(parent) > 1 else _git(repo_path, "hash-object", "-t", "tree", "/dev/null").strip()
        stat = _git(repo_path, "diff", "--numstat", base, newest, *(["--"] + list(paths) if paths else []))
        for line in stat.splitlines():
            parts = line.split("\t")
            if len(parts) == 3:
                files[parts[2]] = {"added": int(parts[0]) if parts[0].isdigit() else 0, "deleted": int(parts[1]) if parts[1].isdigit() else 0}
    else:
        base, newest = "", ""
        for p in paths:
            files[p] = {"added": 0, "deleted": 0}
    sel = _read(os.path.join(path, "selection.json"), {"slug": slug})
    sel.update({"kind": kind, "who": who or (", ".join(paths) if paths else ""), "repo": repo.get("name"), "base": base, "head": newest,
                "commits": commits, "files": [{"path": k, **v} for k, v in sorted(files.items())]})
    _write(os.path.join(path, "selection.json"), sel)
    authors = sorted({c["author"] for c in commits})
    return (f"{len(commits)} commit(s) by {', '.join(authors) or 'anyone'}, {len(files)} file(s), "
            f"+{sum(f['added'] for f in files.values())} -{sum(f['deleted'] for f in files.values())}" + (f", base {base[:9]}" if base else ""))


def domain(root, slug, topic, what, links=()):
    path = os.path.join(folder(root, slug), "domain.json")
    data = _read(path, {"features": []})
    data["topic"] = _limit("topic", topic)
    data["what"] = _limit("what", what)
    out = []
    for link in links:
        title, _, url = link.partition("|")
        if not url.startswith("https://"):
            raise ExplainError("link must be 'Title|https://...'")
        out.append({"title": _limit("link", title), "url": _limit("link", url)})
    data["links"] = out
    _write(path, data)
    return f"domain: {data['topic']}"


def feature(root, slug, fid, name, plain, nodes="", focus=False):
    if not FEATURE_ID.match(fid or ""):
        raise ExplainError("feature id: lowercase letters, digits and dashes")
    path = os.path.join(folder(root, slug), "domain.json")
    data = _read(path, {"features": []})
    feats = [f for f in data.get("features", []) if f.get("id") != fid]
    if len(feats) >= MAX_FEATURES:
        raise ExplainError(f"at most {MAX_FEATURES} features: keep the ones this code uses or that explain it")
    known = {n["id"] for n in _read(os.path.join(folder(root, slug), "map.json"), {}).get("nodes", [])}
    ids = [n for n in (x.strip() for x in nodes.split(",")) if n]
    unknown = [n for n in ids if known and n not in known]
    if unknown:
        raise ExplainError(f"unknown map node(s): {', '.join(unknown)}")
    feats.append({"id": fid, "name": _limit("name", name), "plain": _limit("plain", plain), "nodes": ids, "focus": bool(focus)})
    data["features"] = feats
    _write(path, data)
    return f"feature {fid}{' (used by the explained code)' if focus else ''}"


def note(root, slug, node, text, features=""):
    path = os.path.join(folder(root, slug), "notes.json")
    data = _read(path, {})
    data[node] = {"text": _limit("text", text), "features": [f for f in (x.strip() for x in features.split(",")) if f]}
    _write(path, data)
    return f"note for {node}"


def finish(root, slug):
    marker = os.path.join(root, ".code-village", "explain", "ACTIVE")
    if os.path.isfile(marker):
        os.remove(marker)
    return f"{slug}: read-only mode is off"


def validate(root, slug):
    base = folder(root, slug)
    problems = []
    sel = _read(os.path.join(base, "selection.json"), None)
    if not sel:
        problems.append("selection.json is missing: run 'select'")
    nodes = {n["id"] for n in _read(os.path.join(base, "map.json"), {}).get("nodes", [])}
    if not nodes:
        problems.append("map.json has no nodes: draw the map with tools/map.py --map")
    dom = _read(os.path.join(base, "domain.json"), {})
    for f in dom.get("features", []):
        problems += [f"feature {f['id']}: unknown node {n}" for n in f.get("nodes", []) if n not in nodes]
    for node in _read(os.path.join(base, "notes.json"), {}):
        if node not in nodes:
            problems.append(f"note for unknown node {node}")
    if not os.path.isfile(os.path.join(base, "explanation.md")):
        problems.append("explanation.md is missing")
    return problems


def list_all(root):
    base = os.path.join(root, ".code-village", "explain")
    out = []
    for slug in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        sel = _read(os.path.join(base, slug, "selection.json"), None)
        if sel:
            out.append(f"{slug}: {sel.get('request', '')} ({len(sel.get('commits', []))} commits)")
    return "\n".join(out) or "No explanations yet."


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start"); s.add_argument("slug"); s.add_argument("--request", required=True)
    s = sub.add_parser("select"); s.add_argument("slug")
    s.add_argument("--author", default=""); s.add_argument("--since", default=""); s.add_argument("--pr", default="")
    s.add_argument("--range", default=""); s.add_argument("--path", action="append", default=[]); s.add_argument("--repo", default="")
    s = sub.add_parser("domain"); s.add_argument("slug"); s.add_argument("--topic", required=True); s.add_argument("--what", required=True)
    s.add_argument("--link", action="append", default=[])
    s = sub.add_parser("feature"); s.add_argument("slug"); s.add_argument("--id", required=True); s.add_argument("--name", required=True)
    s.add_argument("--plain", required=True); s.add_argument("--nodes", default=""); s.add_argument("--focus", action="store_true")
    s = sub.add_parser("note"); s.add_argument("slug"); s.add_argument("--node", required=True); s.add_argument("--text", required=True)
    s.add_argument("--features", default="")
    s = sub.add_parser("finish"); s.add_argument("slug")
    s = sub.add_parser("validate"); s.add_argument("slug")
    sub.add_parser("list")
    a = ap.parse_args(argv)
    try:
        root = os.path.realpath(a.dir) if a.dir else find_root()
        if a.cmd == "start":
            print(start(root, a.slug, a.request))
        elif a.cmd == "select":
            print(select(root, a.slug, a.author, a.since, a.pr, a.range, a.path, a.repo))
        elif a.cmd == "domain":
            print(domain(root, a.slug, a.topic, a.what, a.link))
        elif a.cmd == "feature":
            print(feature(root, a.slug, a.id, a.name, a.plain, a.nodes, a.focus))
        elif a.cmd == "note":
            print(note(root, a.slug, a.node, a.text, a.features))
        elif a.cmd == "finish":
            print(finish(root, a.slug))
        elif a.cmd == "validate":
            problems = validate(root, a.slug)
            print("\n".join(problems) if problems else "OK")
            return 1 if problems else 0
        else:
            print(list_all(root))
    except ExplainError as exc:
        print(f"explain: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
