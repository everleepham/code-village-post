#!/usr/bin/env python3
"""Village hub: serves the post-office dashboard and holds the approval gates.

One hub per user, shared by every project and Claude Code session. It listens
on 127.0.0.1 only, checks the Host header, and requires the per-user token
(sent as the X-Village-Token header) on every API call, so other web pages
cannot read the dashboard data or stamp a gate.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.parse
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common  # noqa: E402

VERSION = common.VERSION
DECISIONS = ("approve", "changes", "revert", "stop", "idea", "answer")
MAX_BODY = 1_000_000
MAX_WAIT = 600
IDLE_EXIT_SECONDS = 8 * 3600
MAX_CODE = 400_000
SECRET_FILE = re.compile(r"^(\.env(\..*)?|.*\.(pem|key|p12|pfx|jks|keystore|kdbx)|id_(rsa|dsa|ecdsa|ed25519)(\.pub)?|"
                         r".*credential.*|.*secret.*|\.netrc|\.npmrc|\.pypirc)$", re.I)
DASHBOARD_DIR = os.path.join(common.PLUGIN_ROOT, "ui", "dashboard")
STATIC = {  # the only files the hub serves; nothing is looked up from the request path
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/paper.html": ("paper.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/globe.js": ("globe.js", "text/javascript; charset=utf-8"),
    "/map.js": ("map.js", "text/javascript; charset=utf-8"),
    "/anatomy.js": ("anatomy.js", "text/javascript; charset=utf-8"),
    "/map.css": ("map.css", "text/css; charset=utf-8"),
    "/paper.js": ("paper.js", "text/javascript; charset=utf-8"),
    "/vendor/three.min.js": ("vendor/three.min.js", "text/javascript; charset=utf-8"),
}


def _read_text(path: str, limit: int = 200_000) -> Optional[str]:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read(limit)
    except OSError:
        return None


def _read_json(path: str) -> Optional[dict]:
    text = _read_text(path)
    if text is None:
        return None
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except ValueError:
        return None


def parse_qa_log(text: str, limit: int = 30) -> List[Dict[str, str]]:
    entries = []
    for block in re.split(r"\n(?=## )", text or ""):
        if not block.startswith("## "):
            continue
        head, _, body = block.partition("\n")
        # fixed markers whatever the explanation language; logs from 0.6 and earlier used Hỏi / Trả lời
        q = re.search(r"\*\*(?:Q|Hỏi):\*\*\s*(.*?)(?=\n\*\*(?:A|Trả lời):\*\*|\Z)", body, re.S)
        a = re.search(r"\*\*(?:A|Trả lời):\*\*\s*(.*)", body, re.S)
        if q:
            entries.append({"when": head[3:].strip(), "q": q.group(1).strip(), "a": (a.group(1).strip() if a else "")})
    return entries[-limit:]


def explain_language(project: dict) -> str:
    """The language the explainer answers in: language.explain in project.json, English by default."""
    lang = project.get("language") if isinstance(project, dict) else None
    value = lang.get("explain") if isinstance(lang, dict) else None
    return str(value).strip()[:40] if isinstance(value, str) and value.strip() else "English"


ANATOMY_KEYS = ("id", "repo", "file", "name", "short", "kind", "what", "line", "end", "signature", "container", "node", "note", "status")
STEP_KEYS = ("at", "to", "kind", "text", "line", "carries")


def _anatomy(path: str) -> dict:
    """The parts of anatomy.json the dashboard draws (not the parser's working lists)."""
    data = _read_json(path) or {}
    symbols = [{k: s.get(k) for k in ANATOMY_KEYS} for s in data.get("symbols", []) if isinstance(s, dict)]
    edges = [{k: e.get(k) for k in ("from", "to", "kind", "label", "line")} for e in data.get("edges", []) if isinstance(e, dict)]
    runs = [{"id": r.get("id"), "title": r.get("title"), "steps": [{k: st.get(k) for k in STEP_KEYS} for st in r.get("steps", []) if isinstance(st, dict)]}
            for r in data.get("runs", []) if isinstance(r, dict)]
    return {"symbols": symbols, "edges": edges, "runs": runs}


class Hub:
    def __init__(self, home: str):
        self.home = home
        self.registry_path = os.path.join(home, "registry.json")
        self.lock = threading.Condition()
        self.gates: Dict[str, Dict[str, Any]] = {}
        self.projects: Dict[str, str] = {}
        self.last_seen = time.time()
        self.version = VERSION
        self.stop = lambda: None  # serve() sets it to stop the server
        data = _read_json(self.registry_path) or {}
        for root in data.get("projects", []):
            if os.path.isfile(os.path.join(root, ".code-village", "project.json")):
                self.projects[common.project_id(root)] = root

    # projects -------------------------------------------------------------
    def register(self, root: str) -> Tuple[int, dict]:
        root = os.path.realpath(root or "")
        if not os.path.isfile(os.path.join(root, ".code-village", "project.json")):
            return 400, {"error": "not a Village project (no .code-village/project.json)"}
        pid = common.project_id(root)
        with self.lock:
            self.projects[pid] = root
            tmp = self.registry_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as handle:
                json.dump({"projects": sorted(self.projects.values())}, handle, indent=2)
            os.replace(tmp, self.registry_path)
        return 200, {"id": pid, "root": root}

    def open_gate_for(self, pid: str) -> Optional[dict]:
        for gate in self.gates.values():
            if gate["project"] == pid and gate["status"] == "open":
                return gate
        return None

    def summary(self, pid: str, root: str) -> dict:
        state = _read_json(os.path.join(root, ".code-village", "state.json")) or {}
        project = _read_json(os.path.join(root, ".code-village", "project.json")) or {}
        gate = self.open_gate_for(pid)
        return {
            "id": pid,
            "name": project.get("project") or os.path.basename(root),
            "root": root,
            "task": state.get("task"),
            "phase": state.get("phase", "idle"),
            "active": bool(state.get("active")),
            "step": state.get("step") or {},
            "gate_open": bool(gate),
            "updated_at": state.get("updated_at"),
        }

    def list_projects(self) -> List[dict]:
        with self.lock:
            items = list(self.projects.items())
        return [self.summary(pid, root) for pid, root in items]

    def detail(self, pid: str) -> Tuple[int, dict]:
        root = self.projects.get(pid)
        if not root:
            return 404, {"error": "unknown project"}
        rec = os.path.join(root, ".code-village")
        state = _read_json(os.path.join(rec, "state.json")) or {}
        project = _read_json(os.path.join(rec, "project.json")) or {}
        with self.lock:
            gate = self.open_gate_for(pid)
            gate = self.public_gate(gate) if gate else None
        steps_dir = os.path.join(rec, "steps")
        cards = sorted(f for f in os.listdir(steps_dir) if f.endswith(".md")) if os.path.isdir(steps_dir) else []
        return 200, {
            "summary": self.summary(pid, root),
            "state": state,
            "repos": [{"name": r.get("name"), "access": r.get("access")} for r in project.get("repos", []) if isinstance(r, dict)],
            "explain_language": explain_language(project),
            "gate": gate,
            "qa": parse_qa_log(_read_text(os.path.join(rec, "qa-log.md")) or ""),
            "step_cards": cards,
            "report": _read_text(os.path.join(rec, "report.md"), 20_000),
            "handover_ready": os.path.isfile(os.path.join(rec, "HANDOVER.md")),
            "tour_ready": os.path.isfile(os.path.join(rec, "tour.md")),
            "idea_reviews": sorted((f for f in os.listdir(rec) if re.fullmatch(r"idea-review-\d{1,2}\.md", f)), key=lambda f: int(re.sub(r"\D", "", f))) if os.path.isdir(rec) else [],
        }

    def record(self, pid: str, name: str) -> Tuple[int, dict]:
        root = self.projects.get(pid)
        allowed = re.fullmatch(r"(steps/(?:step|patch)-\d{2,3}\.md|HANDOVER\.md|tour\.md|idea-review-\d{1,2}\.md|plan\.md|understanding\.md|report\.md|context\.md|evaluation-\d+\.md|lessons\.md|rules\.md)", name or "")
        if not root or not allowed:
            return 404, {"error": "not found"}
        text = _read_text(os.path.join(root, ".code-village", name))
        return (200, {"name": name, "text": text}) if text is not None else (404, {"error": "not found"})

    # code map and code ----------------------------------------------------
    def code_map(self, pid: str) -> Tuple[int, dict]:
        root = self.projects.get(pid)
        if not root:
            return 404, {"error": "unknown project"}
        data = _read_json(os.path.join(root, ".code-village", "map.json")) or {"version": 1, "tasks": [], "current_task": None, "nodes": [], "edges": []}
        # the anatomy (functions, interfaces, structs and how they connect) rides along with the map
        data["anatomy"] = _anatomy(os.path.join(root, ".code-village", "anatomy.json"))
        return 200, data

    def _explain_dir(self, root: str, slug: str) -> Optional[str]:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", slug or ""):
            return None
        path = os.path.join(root, ".code-village", "explain", slug)
        return path if os.path.isdir(path) else None

    def explains(self, pid: str) -> Tuple[int, dict]:
        """The /village:explain sessions of a project, newest first."""
        root = self.projects.get(pid)
        if not root:
            return 404, {"error": "unknown project"}
        base = os.path.join(root, ".code-village", "explain")
        # an explanation is in progress while a session still holds a lock for it (locks lapse after 2 hours)
        locks, now = os.path.join(base, "locks"), time.time()
        active = {lock.get("slug") for lock in (_read_json(os.path.join(locks, n)) or {} for n in (os.listdir(locks) if os.path.isdir(locks) else []))
                  if isinstance(lock.get("since"), (int, float)) and now - lock["since"] < 2 * 3600}
        out = []
        for slug in os.listdir(base) if os.path.isdir(base) else []:
            sel = _read_json(os.path.join(base, slug, "selection.json"))
            if sel and self._explain_dir(root, slug):
                out.append({"slug": slug, "request": sel.get("request", ""), "who": sel.get("who", ""), "created": sel.get("created", ""),
                            "commits": len(sel.get("commits") or []), "files": len(sel.get("files") or []), "active": slug in active,
                            "kind": sel.get("kind", ""), "repos": sel.get("repos") or ([sel["repo"]] if sel.get("repo") else [])})
        out.sort(key=lambda e: e["created"], reverse=True)
        return 200, {"explains": out}

    def explain(self, pid: str, slug: str) -> Tuple[int, dict]:
        root = self.projects.get(pid)
        if not root:
            return 404, {"error": "unknown project"}
        path = self._explain_dir(root, slug)
        if not path:
            return 404, {"error": "unknown explanation"}
        text = ""
        try:
            with open(os.path.join(path, "explanation.md"), encoding="utf-8") as handle:
                text = handle.read(MAX_CODE)
        except OSError:
            pass
        sel = _read_json(os.path.join(path, "selection.json")) or {}
        return 200, {"slug": slug, "selection": {k: sel.get(k) for k in ("request", "who", "kind", "flow", "repo", "repos", "parts", "commits", "files", "created")},
                     "map": {**(_read_json(os.path.join(path, "map.json")) or {"tasks": [], "current_task": None, "nodes": [], "edges": []}),
                             "anatomy": _anatomy(os.path.join(path, "anatomy.json"))},
                     "domain": _read_json(os.path.join(path, "domain.json")) or {}, "notes": _read_json(os.path.join(path, "notes.json")) or {},
                     "explanation": text}

    def code(self, pid: str, query: str) -> Tuple[int, dict]:
        """One file of a listed repo, or its diff against the feature branch. Read-only, guarded."""
        root = self.projects.get(pid)
        if not root:
            return 404, {"error": "unknown project"}
        q = urllib.parse.parse_qs(query)
        repo_name, rel, mode = (q.get("repo") or [""])[0], (q.get("path") or [""])[0], (q.get("mode") or ["file"])[0]
        project = _read_json(os.path.join(root, ".code-village", "project.json")) or {}
        repos = [r for r in project.get("repos", []) if isinstance(r, dict)]
        repo = next((r for r in repos if r.get("name") == repo_name), None)
        if repo is None and len(repos) == 1 and not repo_name:
            repo = repos[0]
        if repo is None:
            return 404, {"error": f"repo '{repo_name}' is not listed in project.json"}
        repo_path = os.path.realpath(os.path.join(root, os.path.expanduser(repo.get("path", "."))))
        target = os.path.realpath(os.path.join(repo_path, rel))
        parts = rel.replace("\\", "/").split("/")
        if not rel or os.path.isabs(rel) or ".." in parts or ".git" in parts or not target.startswith(repo_path + os.sep):
            return 400, {"error": "path must be a file inside the repo"}
        if SECRET_FILE.match(os.path.basename(target)):
            return 403, {"error": "this file may hold secrets and is not shown"}
        if mode == "diff":
            slug = (q.get("explain") or [""])[0]
            if slug:
                return self._explain_diff(root, slug, repo.get("name", ""), repo_path, rel)
            return 200, {"mode": "diff", "path": rel, "text": self._diff(root, repo_path, rel, target)}
        try:
            if os.path.getsize(target) > MAX_CODE:
                return 413, {"error": "file too large to show"}
            with open(target, "rb") as handle:
                raw = handle.read()
        except OSError:
            return 404, {"error": "file not found (it may be planned for a later step)"}
        if b"\0" in raw[:8000]:
            return 415, {"error": "binary file"}
        return 200, {"mode": "file", "path": rel, "text": raw.decode("utf-8", "replace")}

    @staticmethod
    def _git(repo_path: str, *args: str) -> Tuple[int, str]:
        try:
            out = subprocess.run(["git", "-C", repo_path, *args], capture_output=True, text=True, timeout=8)
            return out.returncode, out.stdout
        except (OSError, subprocess.SubprocessError):
            return 1, ""

    def _explain_diff(self, root: str, slug: str, repo_name: str, repo_path: str, rel: str) -> Tuple[int, dict]:
        """What the explained commits changed in one file of one repo.

        base..head come from that repo's part in selection.json, never from the URL; a repo
        with no explained commits (a neighbour, or a flow explained as it is today) has no diff.
        """
        path = self._explain_dir(root, slug)
        sel = _read_json(os.path.join(path, "selection.json")) if path else None
        if not sel:
            return 404, {"error": "unknown explanation"}
        parts = [p for p in sel.get("parts") or [] if isinstance(p, dict)]
        if parts:
            part = next((p for p in parts if p.get("repo") == repo_name), {})
        else:  # written before selections had parts: one repo
            part = sel if sel.get("repo") in (None, "", repo_name) else {}
        base, head = part.get("base") or "", part.get("head") or ""
        if not (re.fullmatch(r"[0-9a-f]{7,64}", base) and re.fullmatch(r"[0-9a-f]{7,64}", head)):
            return 200, {"mode": "diff", "path": rel, "text": ""}
        code, text = self._git(repo_path, "diff", "--no-color", "--no-ext-diff", base, head, "--", rel)
        return 200, {"mode": "diff", "path": rel, "text": text[:MAX_CODE] if code == 0 else ""}

    def _diff(self, root: str, repo_path: str, rel: str, target: str) -> str:
        state = _read_json(os.path.join(root, ".code-village", "state.json")) or {}
        project = _read_json(os.path.join(root, ".code-village", "project.json")) or {}
        base = state.get("feature_branch") or project.get("feature_branch") or "HEAD"
        if self._git(repo_path, "rev-parse", "--verify", "--quiet", base + "^{commit}")[0] != 0:
            base = "HEAD"
        code, text = self._git(repo_path, "diff", "--no-color", "--no-ext-diff", base, "--", rel)
        if text.strip():
            return text[:MAX_CODE]
        tracked = self._git(repo_path, "ls-files", "--error-unmatch", "--", rel)[0] == 0
        if not tracked and os.path.isfile(target) and os.path.getsize(target) <= MAX_CODE:
            with open(target, encoding="utf-8", errors="replace") as handle:
                lines = handle.read().splitlines()
            return f"@@ new file: {rel} @@\n" + "\n".join("+" + line for line in lines)
        return ""

    # gates ----------------------------------------------------------------
    @staticmethod
    def public_gate(gate: dict) -> dict:
        return {k: v for k, v in gate.items() if k != "events"}

    def create_gate(self, body: dict) -> Tuple[int, dict]:
        code, reg = self.register(body.get("project_root", ""))
        if code != 200:
            return code, reg
        kind = str(body.get("kind") or "step")[:20]
        questions = []
        if kind == "questions":
            for q in body.get("questions") or []:
                if isinstance(q, dict) and q.get("id") and q.get("text"):
                    questions.append({k: str(q.get(k) or "")[:4000] for k in ("id", "text", "why", "default")})
            if not questions:
                return 400, {"error": "a questions gate needs at least one question with id and text"}
            default_choices = ["answer"]
        else:
            default_choices = ["approve", "changes", "revert"]
        choices = [c for c in body.get("choices") or default_choices if c in DECISIONS]
        if kind == "questions":
            choices = ["answer"]
        elif "answer" in choices:
            choices.remove("answer")
        gate = {
            "id": uuid.uuid4().hex[:12],
            "project": reg["id"],
            "kind": kind,
            "questions": questions,
            "answers": None,
            "step": body.get("step"),
            "title": str(body.get("title") or "Approval needed")[:200],
            "summary": str(body.get("summary") or "")[:60_000],
            "choices": choices or ["approve", "changes"],
            "created": time.time(),
            "status": "open",
            "decision": None,
            "text": None,
            "chat": [],
            "events": [],
        }
        with self.lock:
            for other in self.gates.values():
                if other["project"] == gate["project"] and other["status"] == "open":
                    other["status"] = "superseded"
            self.gates[gate["id"]] = gate
            self.lock.notify_all()
        return 200, {"gate_id": gate["id"], "url_hint": f"#p-{gate['project']}"}

    def decide(self, gid: str, body: dict) -> Tuple[int, dict]:
        decision, text = body.get("decision"), str(body.get("text") or "").strip()[:10_000]
        with self.lock:
            gate = self.gates.get(gid)
            if not gate or gate["status"] != "open":
                return 409, {"error": "this gate is no longer open"}
            if decision not in gate["choices"]:
                return 400, {"error": f"decision must be one of {gate['choices']}"}
            if decision == "changes" and not text:
                return 400, {"error": "tell the team what to change"}
            answers = None
            if decision == "answer":
                raw = body.get("answers")
                if not isinstance(raw, dict):
                    return 400, {"error": "answers must be an object of question id to answer"}
                answers = {}
                for q in gate["questions"]:
                    value = str(raw.get(q["id"]) or "").strip()[:10_000]
                    answers[q["id"]] = value or "default"
            gate.update(status="decided", decision=decision, text=text or None, answers=answers, decided_at=time.time())
            event = {"status": "decided", "decision": decision, "text": text or None}
            if answers is not None:
                event["answers"] = answers
            gate["events"].append(event)
            self.lock.notify_all()
        return 200, {"ok": True}

    def question(self, gid: str, body: dict) -> Tuple[int, dict]:
        text = str(body.get("text") or "").strip()[:5_000]
        if not text:
            return 400, {"error": "empty question"}
        with self.lock:
            gate = self.gates.get(gid)
            if not gate or gate["status"] != "open":
                return 409, {"error": "this gate is no longer open"}
            gate["chat"].append({"role": "me", "text": text, "t": time.time()})
            gate["events"].append({"status": "question", "text": text})
            self.lock.notify_all()
        return 200, {"ok": True}

    def answer(self, gid: str, body: dict) -> Tuple[int, dict]:
        with self.lock:
            gate = self.gates.get(gid)
            if not gate:
                return 404, {"error": "unknown gate"}
            gate["chat"].append({"role": "bot", "text": str(body.get("answer") or "")[:20_000], "t": time.time()})
            self.lock.notify_all()
        return 200, {"ok": True}

    def close(self, gid: str, body: dict) -> Tuple[int, dict]:
        with self.lock:
            gate = self.gates.get(gid)
            if not gate:
                return 404, {"error": "unknown gate"}
            if gate["status"] == "open":
                gate.update(status="closed", decision=body.get("decision"), text=body.get("text"), decided_at=time.time())
            self.lock.notify_all()
        return 200, {"ok": True}

    def wait(self, gid: str, timeout: float) -> Tuple[int, dict]:
        deadline = time.time() + max(1.0, min(timeout, MAX_WAIT))
        with self.lock:
            gate = self.gates.get(gid)
            if not gate:
                return 404, {"error": "unknown gate (the hub may have restarted): open the gate again"}
            while True:
                if gate["events"]:
                    return 200, gate["events"].pop(0)
                if gate["status"] != "open":
                    done = {"status": gate["status"], "decision": gate["decision"], "text": gate["text"]}
                    if gate.get("answers") is not None:
                        done["answers"] = gate["answers"]
                    return 200, done
                remaining = deadline - time.time()
                if remaining <= 0:
                    return 200, {"status": "pending"}
                self.lock.wait(remaining)


def make_handler(hub: Hub, token: str, port: int):
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        server_version = "VillageHub/" + VERSION

        def log_message(self, fmt, *args):  # quiet; errors still reach the log via send_error
            pass

        def _send(self, code: int, payload: Any, ctype: str = "application/json") -> None:
            body = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def _guard(self) -> bool:
            hub.last_seen = time.time()
            if self.headers.get("Host") not in allowed_hosts:
                self._send(403, {"error": "bad host"})
                return False
            if self.path.startswith("/api/") and self.headers.get("X-Village-Token") != token:
                self._send(401, {"error": "missing or wrong token"})
                return False
            return True

        def _body(self) -> Optional[dict]:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                self._send(413, {"error": "too large"})
                return None
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                self._send(400, {"error": "invalid JSON"})
                return None
            if not isinstance(data, dict):
                self._send(400, {"error": "expected an object"})
                return None
            return data

        def do_GET(self):  # noqa: N802
            if not self._guard():
                return
            path, _, query = self.path.partition("?")
            if path in STATIC:
                name, ctype = STATIC[path]
                try:
                    with open(os.path.join(DASHBOARD_DIR, name), "rb") as handle:
                        return self._send(200, handle.read(), ctype)
                except OSError:
                    return self._send(404, {"error": f"{name} is missing from the plugin"})
            if path == "/api/health":
                with hub.lock:
                    busy = any(g["status"] == "open" for g in hub.gates.values())
                return self._send(200, {"ok": True, "version": hub.version, "busy": busy})
            if path == "/api/projects":
                return self._send(200, {"projects": hub.list_projects()})
            m = re.fullmatch(r"/api/projects/([0-9a-f]{10})", path)
            if m:
                return self._send(*hub.detail(m.group(1)))
            m = re.fullmatch(r"/api/projects/([0-9a-f]{10})/map", path)
            if m:
                return self._send(*hub.code_map(m.group(1)))
            m = re.fullmatch(r"/api/projects/([0-9a-f]{10})/explains", path)
            if m:
                return self._send(*hub.explains(m.group(1)))
            m = re.fullmatch(r"/api/projects/([0-9a-f]{10})/explains/([a-z0-9-]{1,40})", path)
            if m:
                return self._send(*hub.explain(m.group(1), m.group(2)))
            m = re.fullmatch(r"/api/projects/([0-9a-f]{10})/code", path)
            if m:
                return self._send(*hub.code(m.group(1), query))
            m = re.fullmatch(r"/api/projects/([0-9a-f]{10})/records/(.+)", path)
            if m:
                return self._send(*hub.record(m.group(1), m.group(2)))
            m = re.fullmatch(r"/api/gates/([0-9a-f]{12})/wait", path)
            if m:
                params = dict(p.split("=", 1) for p in query.split("&") if "=" in p)
                try:
                    timeout = float(params.get("timeout", 120))
                except ValueError:
                    timeout = 120.0
                return self._send(*hub.wait(m.group(1), timeout))
            self._send(404, {"error": "not found"})

        def do_POST(self):  # noqa: N802
            if not self._guard():
                return
            body = self._body()
            if body is None:
                return
            if self.path == "/api/shutdown":
                # a newer plugin version replaces this hub; never while a gate waits for the human
                with hub.lock:
                    if any(g["status"] == "open" for g in hub.gates.values()):
                        return self._send(409, {"error": "a gate is open; try again when it is answered"})
                self._send(200, {"ok": True, "stopping": hub.version})
                threading.Thread(target=hub.stop, daemon=True).start()
                return None
            if self.path == "/api/projects/register":
                return self._send(*hub.register(body.get("root", "")))
            if self.path == "/api/gates":
                return self._send(*hub.create_gate(body))
            m = re.fullmatch(r"/api/gates/([0-9a-f]{12})/(decision|question|answer|close)", self.path)
            if m:
                action = {"decision": hub.decide, "question": hub.question, "answer": hub.answer, "close": hub.close}
                return self._send(*action[m.group(2)](m.group(1), body))
            self._send(404, {"error": "not found"})

    return Handler


def serve(port: int, home: str, token: str) -> ThreadingHTTPServer:
    hub = Hub(home)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(hub, token, port))
    server.daemon_threads = True
    server.hub = hub  # type: ignore[attr-defined]

    def stop() -> None:
        server.shutdown()
        server.server_close()  # free the port for the hub that replaces this one
    hub.stop = stop
    return server


def main() -> int:
    port, home, token = common.port(), common.village_home(), common.load_or_create_token()
    try:
        server = serve(port, home, token)
    except OSError as exc:
        print(f"hub: cannot listen on 127.0.0.1:{port}: {exc}", file=sys.stderr)
        return 1

    def idle_watch() -> None:
        while True:
            time.sleep(300)
            hub = server.hub  # type: ignore[attr-defined]
            busy = any(g["status"] == "open" for g in hub.gates.values())
            if not busy and time.time() - hub.last_seen > IDLE_EXIT_SECONDS:
                os._exit(0)

    threading.Thread(target=idle_watch, daemon=True).start()
    print(f"Village hub {VERSION} on {common.dashboard_url(token)}", file=sys.stderr, flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
