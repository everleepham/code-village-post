#!/usr/bin/env python3
"""The project's code map: a small network of components that grows one task at a time.

Stored in .code-village/map.json and drawn by the dashboard's Code map view.
Agents edit it only through this tool, which keeps labels short, gives every
new node a place next to the nodes it connects to, and never moves a node that
already has a place, so the map grows without reshuffling.

    map.py begin-task idempotent-refunds
    map.py node refund-handler --label "Refund handler" --kind module --repo payment-service \\
        --files internal/refund/handler.go --why "Parses POST /refunds" --existing
    map.py node idem-check --label "Idempotency check" --kind module --planned
    map.py edge refund-handler idem-check --label checks
    map.py built idem-check            # a planned node now exists in code
    map.py changed refund-handler      # this task changed an existing node
    map.py layout                      # place anything still without a position
    map.py summary | show | validate | mermaid [--task ID]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

KINDS = ("module", "api", "db", "queue", "external")
MAX_NODES = 80
MAX_STEP = 40      # numbered steps of a flow, on its edges
LANE_COL, LANE_MAIN, LANE_SIDE = 250, 150, 240  # swimlane layout: column width, lane height without and with side parts
NODE_W, NODE_H = 180, 90  # spacing box used to keep nodes apart
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")


class MapError(Exception):
    pass


# --------------------------------------------------------------------------- storage
def find_map(start: Optional[str] = None) -> str:
    here = os.path.realpath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    while True:
        rec = os.path.join(here, ".code-village")
        if os.path.isdir(rec):
            return os.path.join(rec, "map.json")
        parent = os.path.dirname(here)
        if parent == here:
            raise MapError("no .code-village/ folder found; run /village:init first")
        here = parent


def empty() -> dict:
    return {"version": 1, "tasks": [], "current_task": None, "nodes": [], "edges": []}


def load(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return empty()
    except ValueError as exc:
        raise MapError(f"{path} is not valid JSON: {exc}")
    for key, value in empty().items():
        data.setdefault(key, value)
    return data


def save(path: str, data: dict) -> None:
    validate(data)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


# --------------------------------------------------------------------------- rules
def check_label(text: str, words: int, chars: int, what: str) -> str:
    text = " ".join((text or "").split())
    if not text:
        raise MapError(f"{what} is empty")
    if len(text.split()) > words or len(text) > chars:
        raise MapError(f"{what} '{text}' is too long: at most {words} words and {chars} characters. Simplify it.")
    return text


def validate(data: dict) -> None:
    ids = set()
    for n in data["nodes"]:
        if not ID_RE.match(n.get("id", "")):
            raise MapError(f"bad node id {n.get('id')!r}: use lower-case letters, digits and dashes")
        if n["id"] in ids:
            raise MapError(f"duplicate node id {n['id']}")
        ids.add(n["id"])
        check_label(n.get("label", ""), 3, 24, f"label of {n['id']}")
        if n.get("kind") not in KINDS:
            raise MapError(f"kind of {n['id']} must be one of {', '.join(KINDS)}")
        if n.get("why"):
            check_label(n["why"], 12, 90, f"why of {n['id']}")
    if len(ids) > MAX_NODES:
        raise MapError(f"the map has more than {MAX_NODES} nodes; keep only what matters to the tasks")
    for e in data["edges"]:
        if e["from"] not in ids or e["to"] not in ids:
            raise MapError(f"edge {e['from']} -> {e['to']} points to a missing node")
        if e.get("label"):
            check_label(e["label"], 2, 14, f"label of edge {e['from']} -> {e['to']}")
        if e.get("step") is not None and not (isinstance(e["step"], int) and 1 <= e["step"] <= MAX_STEP):
            raise MapError(f"step of edge {e['from']} -> {e['to']} must be a number from 1 to {MAX_STEP}")


def node_by_id(data: dict, nid: str) -> Optional[dict]:
    return next((n for n in data["nodes"] if n["id"] == nid), None)


def need(data: dict, nid: str) -> dict:
    n = node_by_id(data, nid)
    if not n:
        raise MapError(f"no node {nid!r}; add it first with: map.py node {nid} --label ... --kind ...")
    return n


def current(data: dict) -> str:
    if not data.get("current_task"):
        raise MapError("no current task; run: map.py begin-task <task-slug>")
    return data["current_task"]


# --------------------------------------------------------------------------- layout
def _seed(nid: str) -> Tuple[float, float]:
    h = hashlib.sha1(nid.encode()).digest()
    return h[0] / 255.0, h[1] / 255.0


def _free(x: float, y: float, placed: List[Tuple[float, float]]) -> bool:
    return all(abs(x - px) >= NODE_W or abs(y - py) >= NODE_H for px, py in placed)


def _force_layout(nodes: List[dict], edges: List[dict]) -> None:
    """First map only: a small deterministic spring layout, then spread to avoid overlaps."""
    n = len(nodes)
    if not n:
        return
    pos = {nd["id"]: [_seed(nd["id"])[0] * 800, _seed(nd["id"])[1] * 560] for nd in nodes}
    k = math.sqrt(800 * 560 / n)
    temp = 120.0
    links = [(e["from"], e["to"]) for e in edges if e["from"] in pos and e["to"] in pos]
    for _ in range(300):
        disp = {i: [0.0, 0.0] for i in pos}
        ids = list(pos)
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
                d = max(math.hypot(dx, dy), 0.01)
                f = k * k / d
                disp[a][0] += dx / d * f; disp[a][1] += dy / d * f
                disp[b][0] -= dx / d * f; disp[b][1] -= dy / d * f
        for a, b in links:
            dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
            d = max(math.hypot(dx, dy), 0.01)
            f = d * d / k
            disp[a][0] -= dx / d * f; disp[a][1] -= dy / d * f
            disp[b][0] += dx / d * f; disp[b][1] += dy / d * f
        for i in pos:
            dx, dy = disp[i]
            d = max(math.hypot(dx, dy), 0.01)
            pos[i][0] += dx / d * min(d, temp); pos[i][1] += dy / d * min(d, temp)
        temp = max(2.0, temp * 0.97)
    xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
    # small maps stay compact so they are readable without zooming; big ones cap at 900 x 600
    width, height = min(900.0, max(360.0, 260 * math.sqrt(n))), min(600.0, max(240.0, 170 * math.sqrt(n)))
    sx = width / max(1.0, max(xs) - min(xs)); sy = height / max(1.0, max(ys) - min(ys))
    placed: List[Tuple[float, float]] = []
    for nd in sorted(nodes, key=lambda x: x["id"]):
        x = 100 + (pos[nd["id"]][0] - min(xs)) * sx
        y = 100 + (pos[nd["id"]][1] - min(ys)) * sy
        x, y = round(x / 10) * 10, round(y / 10) * 10
        step = 0
        while not _free(x, y, placed) and step < 200:  # nudge until it has room
            step += 1
            ang = step * 2.4
            x2 = x + math.cos(ang) * 30 * math.sqrt(step); y2 = y + math.sin(ang) * 20 * math.sqrt(step)
            if _free(x2, y2, placed):
                x, y = round(x2 / 10) * 10, round(y2 / 10) * 10
        nd["x"], nd["y"] = x, y
        placed.append((x, y))


def place(data: dict, auto: bool = False) -> int:
    """Give a position to nodes that have none. Placed nodes never move.

    auto=True (after node/edge commands) only places nodes next to neighbours that
    already have a place; the first map and isolated nodes wait for `layout`.
    """
    nodes, edges = data["nodes"], data["edges"]
    placed_nodes = [n for n in nodes if "x" in n]
    unplaced = [n for n in nodes if "x" not in n]
    if not unplaced:
        return 0
    if not placed_nodes:
        if auto:
            return 0
        _force_layout(unplaced, edges)
        return len(unplaced)
    count = 0
    progress = True
    while progress:
        progress = False
        for n in [u for u in nodes if "x" not in u]:
            nbrs = [node_by_id(data, e["to"] if e["from"] == n["id"] else e["from"])
                    for e in edges if n["id"] in (e["from"], e["to"])]
            nbrs = [m for m in nbrs if m and "x" in m]
            if not nbrs:
                continue
            _place_near(n, nbrs, nodes)
            count += 1
            progress = True
    if auto:
        return count
    for n in [u for u in nodes if "x" not in u]:  # isolated: put them in a free spot on the right
        others = [m for m in nodes if "x" in m]
        x = max(m["x"] for m in others) + NODE_W if others else 100
        y = 100
        while not _free(x, y, [(m["x"], m["y"]) for m in others]):
            y += NODE_H
        n["x"], n["y"] = x, y
        count += 1
    return count


def _place_near(n: dict, nbrs: List[dict], nodes: List[dict]) -> None:
    placed = [(m["x"], m["y"]) for m in nodes if "x" in m]
    ax = sum(m["x"] for m in nbrs) / len(nbrs); ay = sum(m["y"] for m in nbrs) / len(nbrs)
    cx = sum(p[0] for p in placed) / len(placed); cy = sum(p[1] for p in placed) / len(placed)
    base = math.atan2(ay - cy, ax - cx) if (ax, ay) != (cx, cy) else 0.0
    for radius in (200, 260, 330, 400, 480, 560, 660):
        for off in (0, 30, -30, 60, -60, 90, -90, 120, -120, 150, -150, 180):
            ang = base + math.radians(off)
            x = round((ax + math.cos(ang) * radius) / 10) * 10
            y = round((ay + math.sin(ang) * radius * 0.7) / 10) * 10
            if _free(x, y, placed):
                n["x"], n["y"] = x, y
                return
    n["x"], n["y"] = round(ax + 700), round(ay)


# --------------------------------------------------------------------------- commands
def cmd_begin_task(data: dict, a) -> str:
    tid = a.task
    if not ID_RE.match(tid):
        raise MapError("task id must be a slug like idempotent-refunds")
    if not any(t["id"] == tid for t in data["tasks"]):
        data["tasks"].append({"id": tid, "started": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    data["current_task"] = tid
    return f"current task: {tid}"


def cmd_node(data: dict, a) -> str:
    n = node_by_id(data, a.id)
    fields = {}
    if a.label is not None:
        fields["label"] = check_label(a.label, 3, 24, "label")
    if a.kind is not None:
        if a.kind not in KINDS:
            raise MapError(f"kind must be one of {', '.join(KINDS)}")
        fields["kind"] = a.kind
    if a.repo is not None:
        fields["repo"] = a.repo
    if a.files is not None:
        fields["files"] = [f.strip() for f in a.files.split(",") if f.strip()]
    if a.why is not None:
        fields["why"] = check_label(a.why, 12, 90, "why")
    if n is None:
        if not ID_RE.match(a.id):
            raise MapError(f"bad node id {a.id!r}: use lower-case letters, digits and dashes")
        if "label" not in fields or "kind" not in fields:
            raise MapError("a new node needs --label and --kind")
        n = {"id": a.id, "files": [], "changed_by": [], "planned": False,
             "added_by": None if a.existing else current(data)}
        if a.planned:
            n["planned"] = True
        n.update(fields)
        data["nodes"].append(n)
        place(data, auto=True)
        return f"added {a.id}" + (" (planned)" if a.planned else "")
    n.update(fields)
    return f"updated {a.id}"


def cmd_edge(data: dict, a) -> str:
    need(data, a.src); need(data, a.dst)
    label = check_label(a.label, 2, 14, "edge label") if a.label else None
    if a.step is not None and not 1 <= a.step <= MAX_STEP:
        raise MapError(f"--step must be a number from 1 to {MAX_STEP}")
    e = next((x for x in data["edges"] if x["from"] == a.src and x["to"] == a.dst), None)
    if e:
        if label:
            e["label"] = label
        if a.step is not None:
            e["step"] = a.step
        if not a.planned:
            e["planned"] = False
        return f"updated edge {a.src} -> {a.dst}"
    edge = {"from": a.src, "to": a.dst, "label": label, "planned": bool(a.planned),
            "added_by": None if a.existing else current(data)}
    if a.step is not None:
        edge["step"] = a.step
    data["edges"].append(edge)
    place(data, auto=True)
    return f"added edge {a.src} -> {a.dst}"


def cmd_built(data: dict, a) -> str:
    n = need(data, a.id)
    n["planned"] = False
    for e in data["edges"]:
        if n["id"] in (e["from"], e["to"]) and e.get("added_by") == n.get("added_by"):
            other = node_by_id(data, e["to"] if e["from"] == n["id"] else e["from"])
            if other and not other.get("planned"):
                e["planned"] = False
    return f"{a.id} is built"


def cmd_changed(data: dict, a) -> str:
    n = need(data, a.id)
    task = current(data)
    if n.get("added_by") == task:
        return f"{a.id} is new in this task; nothing to mark"
    if task not in n["changed_by"]:
        n["changed_by"].append(task)
    return f"{a.id} marked as changed by {task}"


def cmd_drop(data: dict, a) -> str:
    n = need(data, a.id)
    if not n.get("planned") or n.get("added_by") != data.get("current_task"):
        raise MapError("only planned nodes of the current task can be dropped")
    data["nodes"] = [m for m in data["nodes"] if m["id"] != a.id]
    data["edges"] = [e for e in data["edges"] if a.id not in (e["from"], e["to"])]
    return f"dropped {a.id}"


def lane_layout(data: dict) -> int:
    """One horizontal lane per repo, the flow read left to right by its numbered steps.

    Lanes come in the order the flow first reaches them (parts outside the listed repos,
    such as a broker or a database, share one lane). A step into the lane just above or
    below drops straight into it; any other step moves one column right, so no line runs
    through another part. Parts that are not on the flow (neighbours) sit on a second row
    of their repo's lane, away from the lines.
    """
    nodes, edges = data["nodes"], data["edges"]
    if not nodes:
        return 0
    repo_of = {n["id"]: n.get("repo") or "" for n in nodes}
    stepped = sorted((e for e in edges if e.get("step")), key=lambda e: e["step"])
    order: List[str] = []
    for e in stepped:
        for nid in (e["from"], e["to"]):
            if nid not in order:
                order.append(nid)
    lanes: List[str] = []
    for nid in order + [n["id"] for n in nodes]:
        if repo_of[nid] not in lanes:
            lanes.append(repo_of[nid])
    lane = {r: i for i, r in enumerate(lanes)}
    preds: Dict[str, List[str]] = {}
    for e in stepped:
        preds.setdefault(e["to"], []).append(e["from"])
    col: Dict[str, int] = {}
    last = {r: -1 for r in lanes}
    for nid in order:
        c = last[repo_of[nid]] + 1
        for p in preds.get(nid, []):
            if p in col:
                adjacent = abs(lane[repo_of[p]] - lane[repo_of[nid]]) == 1
                c = max(c, col[p] + (0 if adjacent else 1))
        col[nid] = c
        last[repo_of[nid]] = c
    # a straight drop between two lanes passes the second row of the upper one: keep that spot free
    blocked = {(min(lane[repo_of[e["from"]]], lane[repo_of[e["to"]]]), col[e["from"]]) for e in stepped
               if col.get(e["from"]) == col.get(e["to"]) and repo_of[e["from"]] != repo_of[e["to"]]}
    flow_lanes = {lane[repo_of[x]] for x in col}
    main = {(lane[repo_of[x]], c) for x, c in col.items()}
    second: Dict[str, Tuple[int, int, int]] = {}
    for n in nodes:
        nid = n["id"]
        if nid in col:
            continue
        li = lane[repo_of[nid]]
        near = [col[m] for e in edges for m in ((e["to"],) if e["from"] == nid else (e["from"],) if e["to"] == nid else ()) if m in col]
        start = min(near) if near else last[repo_of[nid]] + 1
        row = 1 if li in flow_lanes else 0  # a lane with no flow part uses its first row
        used = {(l2, c2, r2) for l2, c2, r2 in second.values()}
        for off in (0, 1, -1, 2, -2, 3, -3, 4, 5, 6, 7, 8):
            c = start + off
            if c < 0 or (li, c, row) in used or (row == 1 and (li, c) in blocked) or (row == 0 and (li, c) in main):
                continue
            break
        second[nid] = (li, c, row)
    out, top = [], 40
    for r in lanes:
        h = LANE_SIDE if any(v[0] == lane[r] and v[2] == 1 for v in second.values()) else LANE_MAIN
        for n in nodes:
            if repo_of[n["id"]] != r:
                continue
            c, row = (col[n["id"]], 0) if n["id"] in col else second[n["id"]][1:]
            n["x"], n["y"] = 160 + c * LANE_COL, top + 75 + row * 90
        out.append({"repo": r, "label": r or "outside the repos", "y": top, "h": h})
        top += h + 16
    data["lanes"] = out
    return len(nodes)


def cmd_layout(data: dict, a) -> str:
    if a.lanes:
        return f"placed {lane_layout(data)} node(s) in {len(data['lanes'])} lane(s)"
    data.pop("lanes", None)
    if a.reset:
        for n in data["nodes"]:
            n.pop("x", None); n.pop("y", None)
    return f"placed {place(data)} node(s)"


def task_summary(data: dict, task: Optional[str] = None) -> dict:
    task = task or data.get("current_task")
    new = [n for n in data["nodes"] if n.get("added_by") == task]
    return {
        "task": task,
        "new": [n["label"] for n in new if not n.get("planned")],
        "planned": [n["label"] for n in new if n.get("planned")],
        "changed": [n["label"] for n in data["nodes"] if task in n.get("changed_by", [])],
        "nodes": len(data["nodes"]),
    }


def cmd_summary(data: dict, a) -> str:
    s = task_summary(data)
    parts = [f"+{len(s['new'])} new"] + ([f"{len(s['changed'])} changed"] if s["changed"] else []) + \
            ([f"{len(s['planned'])} planned"] if s["planned"] else [])
    detail = "; ".join(x for x in [", ".join(s["new"]), ("changed: " + ", ".join(s["changed"])) if s["changed"] else "",
                                    ("planned: " + ", ".join(s["planned"])) if s["planned"] else ""] if x)
    return f"Map: {', '.join(parts)} ({s['nodes']} nodes)" + (f" · {detail}" if detail else "")


def cmd_show(data: dict, a) -> str:
    lines = [f"task: {data.get('current_task')}  nodes: {len(data['nodes'])}  edges: {len(data['edges'])}"]
    for n in data["nodes"]:
        tag = n.get("added_by") or "existing"
        extra = (" planned" if n.get("planned") else "") + (f" changed:{','.join(n['changed_by'])}" if n.get("changed_by") else "")
        lines.append(f"- {n['id']} [{n['kind']}] {n['label']} ({tag}{extra}) {' '.join(n.get('files', []))}".rstrip())
    for e in data["edges"]:
        lines.append(f"  {e['from']} -> {e['to']}" + (f" ({e['label']})" if e.get("label") else "") + (" planned" if e.get("planned") else ""))
    return "\n".join(lines)


def cmd_validate(data: dict, a) -> str:
    validate(data)
    return f"ok: {len(data['nodes'])} nodes, {len(data['edges'])} edges"


SHAPES = {"module": ("[", "]"), "api": ("([", "])"), "db": ("[(", ")]"), "queue": (">", "]"), "external": ("{{", "}}")}


def cmd_mermaid(data: dict, a) -> str:
    task = a.task or data.get("current_task")
    nodes = data["nodes"]
    if a.task_only:
        core = {n["id"] for n in nodes if n.get("added_by") == task or task in n.get("changed_by", [])}
        keep = set(core)
        for e in data["edges"]:
            if e["from"] in core or e["to"] in core:
                keep |= {e["from"], e["to"]}
        nodes = [n for n in nodes if n["id"] in keep]
    ids = {n["id"] for n in nodes}
    out = ["flowchart LR"]
    repos = sorted({n.get("repo") or "" for n in nodes})
    groups = [(r, [n for n in nodes if (n.get("repo") or "") == r]) for r in repos] if len(repos) > 1 else [("", nodes)]
    for repo, members in groups:
        pad = "  "
        if repo:  # several repos: one box per repo
            out.append(f'  subgraph {re.sub(r"[^A-Za-z0-9_]", "_", repo)}["{repo}"]')
            pad = "    "
        for n in members:
            o, c = SHAPES[n["kind"]]
            label = n["label"].replace('"', "'")
            cls = "now" if n.get("added_by") == task else ("earlier" if n.get("added_by") else "existing")
            out.append(f'{pad}{n["id"].replace("-", "_")}{o}"{label}"{c}:::{cls}')
            if task in n.get("changed_by", []):
                out.append(f'{pad}class {n["id"].replace("-", "_")} changed')
            if n.get("planned"):
                out.append(f'{pad}class {n["id"].replace("-", "_")} planned')
        if repo:
            out.append("  end")
    for e in sorted(data["edges"], key=lambda x: x.get("step") or MAX_STEP + 1):
        if e["from"] in ids and e["to"] in ids:
            arrow = "-.->" if e.get("planned") else "-->"
            # "1. x" would read as a Markdown list in Mermaid, so the step number uses a dot in the middle
            text = " · ".join(t for t in (str(e["step"]) if e.get("step") else "", e.get("label") or "") if t)
            lab = (f'|"{text}"|' if e.get("step") else f"|{text}|") if text else ""
            out.append(f'  {e["from"].replace("-", "_")} {arrow}{lab} {e["to"].replace("-", "_")}')
    out += ["  classDef existing fill:#fffaf1,stroke:#2f3b5c,color:#2f3b5c",
            "  classDef earlier fill:#c9b6f2,stroke:#2f3b5c,color:#2f3b5c",
            "  classDef now fill:#e8604f,stroke:#2f3b5c,color:#ffffff",
            "  classDef changed stroke:#e8604f,stroke-width:3px",
            "  classDef planned stroke-dasharray:6 5,fill:transparent,color:#2f3b5c"]
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Edit the Village code map (.code-village/map.json).")
    p.add_argument("--dir", help="project folder (default: search upwards from here)")
    p.add_argument("--map", help="map file to edit instead of .code-village/map.json (explanations use .code-village/explain/<slug>/map.json)")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("begin-task"); s.add_argument("task")
    s = sub.add_parser("node"); s.add_argument("id"); s.add_argument("--label"); s.add_argument("--kind")
    s.add_argument("--repo"); s.add_argument("--files", help="comma-separated paths relative to the repo")
    s.add_argument("--why", help="one short line: what it does"); s.add_argument("--planned", action="store_true")
    s.add_argument("--existing", action="store_true", help="part of the code before this task")
    s = sub.add_parser("edge"); s.add_argument("src"); s.add_argument("dst"); s.add_argument("--label")
    s.add_argument("--planned", action="store_true"); s.add_argument("--existing", action="store_true")
    s.add_argument("--step", type=int, help="number of this step in a flow (1, 2, 3...), drawn on the edge")
    for name in ("built", "changed", "drop"):
        sub.add_parser(name).add_argument("id")
    s = sub.add_parser("layout"); s.add_argument("--reset", action="store_true")
    s.add_argument("--lanes", action="store_true", help="one lane per repo, the flow left to right by its --step numbers")
    for name in ("summary", "show", "validate"):
        sub.add_parser(name)
    s = sub.add_parser("mermaid"); s.add_argument("--task"); s.add_argument("--task-only", action="store_true")
    a = p.parse_args(argv)
    try:
        path = os.path.join(a.dir, ".code-village", "map.json") if a.dir else find_map()
        if a.map:
            path = a.map if os.path.isabs(a.map) else os.path.join(os.path.dirname(os.path.dirname(path)), a.map)
            os.makedirs(os.path.dirname(path), exist_ok=True)
        data = load(path)
        handler = globals()["cmd_" + a.cmd.replace("-", "_")]
        text = handler(data, a)
        if a.cmd not in ("summary", "show", "validate", "mermaid"):
            save(path, data)
        print(text)
        return 0
    except MapError as exc:
        print(f"map: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
