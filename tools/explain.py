#!/usr/bin/env python3
"""Records for /village:explain: explain a part of the codebase without changing it.

Each explanation lives in .code-village/explain/<slug>/:
  selection.json  what is being explained: the commits (by a person, a PR, a range) or paths
  map.json        its own code map (edit it with tools/map.py --map .code-village/explain/<slug>/map.json)
  domain.json     the domain panel: what the technology is, and which of its features the code uses
  notes.json      one plain note per map node, shown when the human clicks the node
  explanation.md  the written explanation (by the explainer)

    explain.py start <slug> --request "<the human's words>" --session <id>   locks that session only (read-only mode)
    explain.py lock <slug> --session <id>          read-only mode to add to an explanation that exists (keeps its request)
    explain.py latest                              the newest explanation's slug
    explain.py select <slug> [--author NAME] [--since "30 days ago"] [--pr N] [--range A..B] [--path P ...]
                             [--repo NAME | --all-repos] [--flow "sync inventory"] [--add]
        one part per repo; --add adds a repo's part instead of starting over, so a selection can span repos
    explain.py select <slug> --overview             the big picture: every listed repo, as the code is today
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
import time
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
SESSION = re.compile(r"[A-Za-z0-9_-]{8,80}")


def _locks(root):
    return os.path.join(root, ".code-village", "explain", "locks")


def start(root, slug, request, session=""):
    """Record the request and lock this Claude Code session (only it) into read-only mode."""
    path = folder(root, slug)
    os.makedirs(path, exist_ok=True)
    sel = _read(os.path.join(path, "selection.json"), {})
    sel.update({"slug": slug, "request": _limit("request", request), "created": sel.get("created") or _dt.datetime.now().isoformat(timespec="minutes")})
    _write(os.path.join(path, "selection.json"), sel)
    # without a session id (Claude Code older than 2.1.9) the lock holds every session, for 30 minutes
    name = session if SESSION.fullmatch(session or "") else "any"
    os.makedirs(_locks(root), exist_ok=True)
    _write(os.path.join(_locks(root), name + ".json"), {"slug": slug, "since": time.time()})
    who = "this session" if name != "any" else "every session on this repo (for at most 30 minutes)"
    return f"explaining {slug}: read-only for {who} until 'finish'"


def lock(root, slug, session=""):
    """Read-only mode for this session on an explanation that already exists (to add to it)."""
    path = folder(root, slug)
    if not os.path.isfile(os.path.join(path, "selection.json")):
        raise ExplainError(f"no explanation '{slug}': see explain.py list")
    name = session if SESSION.fullmatch(session or "") else "any"
    os.makedirs(_locks(root), exist_ok=True)
    _write(os.path.join(_locks(root), name + ".json"), {"slug": slug, "since": time.time()})
    return f"{slug}: read-only for {'this session' if name != 'any' else 'every session on this repo (for at most 30 minutes)'} until 'finish'"


def latest(root):
    """The newest explanation's slug."""
    base = os.path.join(root, ".code-village", "explain")
    found = [(_read(os.path.join(base, s, "selection.json"), {}).get("created", ""), os.path.getmtime(os.path.join(base, s)), s)
             for s in (os.listdir(base) if os.path.isdir(base) else []) if os.path.isfile(os.path.join(base, s, "selection.json"))]
    if not found:
        raise ExplainError("No explanations yet.")
    return max(found)[2]


def _repo_path(root, repo):
    return os.path.realpath(os.path.join(root, os.path.expanduser(repo.get("path", "."))))


def _pick_commits(repo_path, author="", since="", pr="", rng="", paths=()):
    """The commits of one repo that match; returns (kind, who, commits, base, head, files)."""
    args = ["log", "--no-merges", f"--max-count={MAX_COMMITS}", "--format=%H%x1f%h%x1f%an%x1f%ae%x1f%ad%x1f%s", "--date=short"]
    who, kind = "", "paths"
    if pr:
        # a GitHub pull request fetched locally as refs/village/pr-<n> (see the skill)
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
    if paths:
        args += ["--"] + list(paths)
    rows = [line.split("\x1f") for line in _git(repo_path, *args).splitlines() if line.strip()]
    commits = [{"sha": r[0], "short": r[1], "author": r[2], "email": r[3], "date": r[4], "subject": r[5][:200]} for r in rows if len(r) == 6]
    if author and kind == "author" and commits:
        # the names git knows them by read better in the legend than the login that found them
        who = ", ".join(sorted({c["author"] for c in commits})[:3])
    files, base, newest = {}, "", ""
    if commits:
        oldest, newest = commits[-1]["sha"], commits[0]["sha"]
        parent = _git(repo_path, "rev-list", "--parents", "-n", "1", oldest).split()
        base = parent[1] if len(parent) > 1 else _git(repo_path, "hash-object", "-t", "tree", "/dev/null").strip()
        stat = _git(repo_path, "diff", "--numstat", base, newest, *(["--"] + list(paths) if paths else []))
        for line in stat.splitlines():
            cols = line.split("\t")
            if len(cols) == 3:
                files[cols[2]] = {"added": int(cols[0]) if cols[0].isdigit() else 0, "deleted": int(cols[1]) if cols[1].isdigit() else 0}
    return kind, who, commits, base, newest, files


def select_overview(root, slug):
    """The big picture: every listed repo, as the code is today (tools/overview.py scans them)."""
    path = folder(root, slug)
    repos = _repos(root)
    sel = _read(os.path.join(path, "selection.json"), {"slug": slug})
    names = [r.get("name") for r in repos]
    sel.update({"kind": "overview", "who": "the whole codebase", "flow": "", "repos": names, "repo": names[0] if names else "",
                "parts": [{"repo": n, "kind": "overview", "base": "", "head": "", "commits": [], "files": []} for n in names],
                "base": "", "head": "", "commits": [], "files": []})
    _write(os.path.join(path, "selection.json"), sel)
    return f"the big picture of {', '.join(names)}, as the code is today"


def select(root, slug, author="", since="", pr="", rng="", paths=(), repo_name="", flow="", add=False, all_repos=False):
    """Record what is explained. Each repo gets its own part (commits, base..head, files).

    Without --add the selection starts over; with --add this repo's part is added or replaced,
    so a flow or a person's work can span several repos. --all-repos looks in every listed repo.
    """
    path = folder(root, slug)
    repos = _repos(root)
    if flow:
        flow = _limit("topic", flow)
        if pr or rng or author:
            raise ExplainError("a flow is explained as the code is today: give --path, not commits")
    if all_repos:
        if paths or pr:
            raise ExplainError("--all-repos looks for commits (--author, --since, --range) in every repo; give paths per repo with --add --repo")
        chosen = repos
    elif repo_name:
        chosen = [r for r in repos if r.get("name") == repo_name]
        if not chosen:
            raise ExplainError(f"repo '{repo_name}' is not in .code-village/project.json (listed: {', '.join(r.get('name', '?') for r in repos)})")
    else:
        chosen = repos[:1]
    if flow and not paths:
        # name the flow first; the explainer traces it and adds each repo's paths with --add
        sel = _read(os.path.join(path, "selection.json"), {"slug": slug})
        if not add:
            sel.update({"parts": [], "repos": [], "repo": "", "base": "", "head": "", "commits": [], "files": []})
        sel.update({"kind": "flow", "flow": flow, "who": flow})
        _write(os.path.join(path, "selection.json"), sel)
        return f"flow '{flow}': no paths yet; add each repo's part with: select {slug} --flow \"{flow}\" --add --repo <name> --path <path>"
    new_parts, kind, who = [], "paths", ""
    for repo in chosen:
        repo_path = _repo_path(root, repo)
        if flow:
            missing = [p for p in paths if not os.path.exists(os.path.join(repo_path, p))]
            if missing:
                raise ExplainError(f"not found in {repo.get('name')}: {', '.join(missing)}")
            k, w, commits, base, head, files = "flow", flow, [], "", "", {p: {"added": 0, "deleted": 0} for p in paths}
        else:
            k, w, commits, base, head, files = _pick_commits(repo_path, author, since, pr, rng, paths)
            if not commits and k == "paths":
                files = {p: {"added": 0, "deleted": 0} for p in paths}
        if not commits and not files and not flow:
            continue
        kind, who = k, w
        new_parts.append({"repo": repo.get("name"), "kind": k, "base": base, "head": head,
                          "commits": [{**c, "repo": repo.get("name")} for c in commits],
                          "files": [{"path": f, "repo": repo.get("name"), **v} for f, v in sorted(files.items())]})
    if not new_parts or (kind != "paths" and kind != "flow" and not any(p["commits"] for p in new_parts)):
        where = "any listed repo" if all_repos else f"repo {chosen[0].get('name')}"
        raise ExplainError(f"no commits match in {where}: check the name (git log uses the author's name or email, not always "
                           "the GitHub login), widen --since, or try --all-repos")
    sel = _read(os.path.join(path, "selection.json"), {"slug": slug})
    keep = [p for p in sel.get("parts", []) if add and p.get("repo") not in {n["repo"] for n in new_parts}]
    parts = keep + new_parts
    first = parts[0]
    flow = flow or (sel.get("flow") if add else "")
    if kind == "author":
        # every author found in every part, by the names git knows them by
        who = ", ".join(sorted({c["author"] for p in parts for c in p["commits"]})[:3])
    sel.update({"kind": "flow" if flow else kind, "who": flow or who or ", ".join(f["path"] for p in parts for f in p["files"])[:120],
                "flow": flow, "parts": parts, "repos": [p["repo"] for p in parts],
                # the first part also sits at the top for one-repo readers (and older dashboards)
                "repo": first["repo"], "base": first["base"], "head": first["head"],
                "commits": [c for p in parts for c in p["commits"]], "files": [f for p in parts for f in p["files"]]})
    _write(os.path.join(path, "selection.json"), sel)
    lines = []
    for p in parts:
        add_n, del_n = sum(f["added"] for f in p["files"]), sum(f["deleted"] for f in p["files"])
        if p["commits"]:
            authors = sorted({c["author"] for c in p["commits"]})
            lines.append(f"{p['repo']}: {len(p['commits'])} commit(s) by {', '.join(authors)}, {len(p['files'])} file(s), +{add_n} -{del_n}, base {p['base'][:9]}")
        else:
            lines.append(f"{p['repo']}: {len(p['files'])} path(s){' in the ' + flow + ' flow' if flow else ''}, as the code is today")
    return "\n".join(lines)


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
    """Lift every lock taken for this explanation."""
    folder_ = _locks(root)
    for name in os.listdir(folder_) if os.path.isdir(folder_) else []:
        if name.endswith(".json") and _read(os.path.join(folder_, name), {}).get("slug") == slug:
            os.remove(os.path.join(folder_, name))
    return f"{slug}: read-only mode is off"


def validate(root, slug):
    base = folder(root, slug)
    problems = []
    sel = _read(os.path.join(base, "selection.json"), None)
    if not sel:
        problems.append("selection.json is missing: run 'select'")
    the_map = _read(os.path.join(base, "map.json"), {})
    nodes = {n["id"] for n in the_map.get("nodes", [])}
    if not nodes:
        problems.append("map.json has no nodes: draw the map with tools/map.py --map")
    if sel and sel.get("kind") == "overview":
        ov = _read(os.path.join(base, "overview.json"), None)
        if not ov:
            problems.append("overview.json is missing: run tools/overview.py scan <slug>")
        elif not ov.get("next"):
            problems.append("say which flows to explain next: tools/overview.py next <slug> --flow ... --why ...")
    if sel and sel.get("kind") == "flow" and not any(p.get("files") for p in sel.get("parts", [])):
        problems.append("the flow has no paths yet: select <slug> --flow ... --add --repo <name> --path <path>, once per repo")
    names = [r.get("name") for r in _repos(root)]
    if len(names) > 1:
        # several repos: the dashboard needs each node's repo to show its code
        for n in the_map.get("nodes", []):
            if n.get("files") and n.get("repo") not in names:
                problems.append(f"node {n['id']}: has files but --repo is {n.get('repo') or 'missing'} (one of: {', '.join(names)})")
    if sel and sel.get("kind") == "flow" and the_map.get("edges") and not any(e.get("step") for e in the_map["edges"]):
        problems.append("number the flow's steps on its edges: map.py --map ... edge <a> <b> --label ... --step <n>")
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
            what = "the big picture" if sel.get("kind") == "overview" else f"{len(sel.get('commits', []))} commits"
            out.append(f"{slug}: {sel.get('request', '')} ({what})")
    return "\n".join(out) or "No explanations yet."


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("lock"); s.add_argument("slug"); s.add_argument("--session", default="")
    sub.add_parser("latest")
    s = sub.add_parser("start"); s.add_argument("slug"); s.add_argument("--request", required=True)
    s.add_argument("--session", default="", help="the Claude Code session id: only that session becomes read-only")
    s = sub.add_parser("select"); s.add_argument("slug")
    s.add_argument("--author", default=""); s.add_argument("--since", default=""); s.add_argument("--pr", default="")
    s.add_argument("--range", default=""); s.add_argument("--path", action="append", default=[]); s.add_argument("--repo", default="")
    s.add_argument("--flow", default="", help="name of a flow to explain as the code is today, e.g. 'sync inventory'")
    s.add_argument("--add", action="store_true", help="add or replace this repo's part instead of starting over")
    s.add_argument("--all-repos", action="store_true", help="look for the commits in every repo of project.json")
    s.add_argument("--overview", action="store_true", help="the big picture: every listed repo, as the code is today")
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
        if a.cmd == "lock":
            print(lock(root, a.slug, a.session))
        elif a.cmd == "latest":
            print(latest(root))
        elif a.cmd == "start":
            print(start(root, a.slug, a.request, a.session))
        elif a.cmd == "select":
            if a.overview:
                if a.author or a.pr or a.range or a.path or a.flow:
                    raise ExplainError("--overview covers every repo as it is today: give it alone")
                print(select_overview(root, a.slug))
            else:
                print(select(root, a.slug, a.author, a.since, a.pr, a.range, a.path, a.repo, a.flow, a.add, a.all_repos))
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
