#!/usr/bin/env python3
"""Village MCP server (stdio, JSON-RPC 2.0, standard library only).

Gives the Postmaster five tools to run approval gates on the dashboard:
dashboard_url, gate_open, gate_wait, gate_answer and gate_close. The hub is
started in the background on first use and shared by all sessions.
Only JSON-RPC goes to stdout; diagnostics go to stderr.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
from typing import Any, Callable, Dict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common  # noqa: E402

SERVER_INFO = {"name": "village-post", "version": common.VERSION}
DEFAULT_PROTOCOL = "2025-06-18"

CHOICES = {"type": "array", "items": {"type": "string", "enum": ["approve", "changes", "revert", "stop", "idea"]}}
QUESTION = {
    "type": "object",
    "properties": {
        "id": {"type": "string", "description": "Q number, e.g. Q7"},
        "text": {"type": "string"},
        "why": {"type": "string", "description": "Why it matters, one line"},
        "default": {"type": "string", "description": "Suggested default answer"},
    },
    "required": ["id", "text"],
}
TOOLS = [
    {
        "name": "dashboard_url",
        "description": "Start the Village dashboard if needed, register this project, and return the URL to show the human. Call once at the start of a run. With explain=<slug> the URL opens that /village:explain explanation.",
        "inputSchema": {"type": "object", "properties": {"explain": {"type": "string", "pattern": "^[a-z0-9-]{1,40}$", "description": "Slug of a /village:explain explanation to open"}},
                        "additionalProperties": False},
    },
    {
        "name": "gate_open",
        "description": "Open a gate on the dashboard (the letter on the human's desk): an approval, or with kind=questions a round of interrogation questions to answer. Returns gate_id. Then call gate_wait.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": ["questions", "understanding", "plan", "step", "patch", "split", "final"]},
                "step": {"type": "integer", "description": "Step number for step gates"},
                "title": {"type": "string", "description": "One line: what is being approved"},
                "summary": {"type": "string", "description": "The gate card in Markdown (about 25 lines; tables and code blocks allowed)"},
                "choices": {**CHOICES, "description": "Default: approve, changes, revert. Plan gate: approve, changes, idea (the human describes their own approach; the decision text is the idea). Final gate: approve (shown as Merge), changes, stop. Ignored for kind=questions."},
                "questions": {"type": "array", "items": QUESTION, "description": "Only for kind=questions: the planner's interrogation round. The human answers each one (empty means 'use the default')."},
            },
            "required": ["kind", "title", "summary"],
            "additionalProperties": False,
        },
    },
    {
        "name": "gate_wait",
        "description": "Wait for the human at an open gate. Returns {status: decided, decision, text} (for kind=questions: decision=answer and answers {id: text}, where 'default' means use the suggested default) | {status: question, text} | {status: pending}. On pending, call again. On question, get the explainer's answer, send it with gate_answer, then call gate_wait again.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "gate_id": {"type": "string"},
                "timeout_seconds": {"type": "integer", "minimum": 5, "maximum": 600, "default": 300},
            },
            "required": ["gate_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "gate_answer",
        "description": "Show the explainer's answer to the human's question in the dashboard chat of this gate.",
        "inputSchema": {
            "type": "object",
            "properties": {"gate_id": {"type": "string"}, "question": {"type": "string"}, "answer": {"type": "string"}},
            "required": ["gate_id", "answer"],
            "additionalProperties": False,
        },
    },
    {
        "name": "gate_close",
        "description": "Close a gate that the human answered in the chat instead of the dashboard, recording their decision.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "gate_id": {"type": "string"},
                "decision": {"type": "string", "enum": ["approve", "changes", "revert", "stop"]},
                "text": {"type": "string"},
            },
            "required": ["gate_id", "decision"],
            "additionalProperties": False,
        },
    },
]


def project_root() -> str:
    return os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()


def _hub() -> None:
    if not common.ensure_hub():
        raise RuntimeError("the Village hub did not start; see ~/.code-village/hub.log. Run this gate in the chat instead.")


def tool_dashboard_url(args: dict) -> Any:
    explain = args.get("explain") or ""
    if explain and not re.fullmatch(r"[a-z0-9-]{1,40}", str(explain)):
        raise ValueError("explain must be a slug: lowercase letters, digits and dashes")
    _hub()
    root = project_root()
    reg = common.call("POST", "/api/projects/register", {"root": root})
    out = {"url": common.dashboard_url(common.load_or_create_token(), root, explain=explain), "project_id": reg.get("id")}
    if common.STALE_HUB:
        old, why = common.STALE_HUB
        out["note"] = (f"The dashboard is still served by Village {old}; this plugin is {common.VERSION}. Tell the human: "
                       + ("it switches by itself once the letter waiting on the dashboard is answered." if why == "busy" else
                          "that version cannot be stopped from here, so run  pkill -f \"village.*server/hub.py\"  once, then open the dashboard again."))
    return out


def tool_gate_open(args: dict) -> Any:
    _hub()
    body = {k: args.get(k) for k in ("kind", "step", "title", "summary", "choices", "questions")}
    body["project_root"] = project_root()
    return common.call("POST", "/api/gates", body)


def _gate_id(args: dict) -> str:
    gid = str(args.get("gate_id") or "")
    if not re.fullmatch(r"[0-9a-f]{12}", gid):
        raise ValueError("gate_id must be the 12-character id returned by gate_open")
    return gid


def tool_gate_wait(args: dict) -> Any:
    _hub()
    args = {**args, "gate_id": _gate_id(args)}
    timeout = max(5, min(int(args.get("timeout_seconds") or 300), 600))
    return common.call("GET", f"/api/gates/{args['gate_id']}/wait?timeout={timeout}", timeout=timeout + 15)


def tool_gate_answer(args: dict) -> Any:
    _hub()
    args = {**args, "gate_id": _gate_id(args)}
    return common.call("POST", f"/api/gates/{args['gate_id']}/answer", {"question": args.get("question"), "answer": args["answer"]})


def tool_gate_close(args: dict) -> Any:
    _hub()
    args = {**args, "gate_id": _gate_id(args)}
    return common.call("POST", f"/api/gates/{args['gate_id']}/close", {"decision": args["decision"], "text": args.get("text")})


HANDLERS: Dict[str, Callable[[dict], Any]] = {
    "dashboard_url": tool_dashboard_url,
    "gate_open": tool_gate_open,
    "gate_wait": tool_gate_wait,
    "gate_answer": tool_gate_answer,
    "gate_close": tool_gate_close,
}


def _error_text(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        try:
            return json.loads(exc.read().decode("utf-8")).get("error", str(exc))
        except (ValueError, OSError):
            return str(exc)
    return str(exc)


def handle(message: dict) -> Any:
    """Return a JSON-RPC response for a request, or None for a notification."""
    method, mid = message.get("method"), message.get("id")
    if mid is None:
        return None  # notifications (initialized, cancelled, ...) need no reply
    if method == "initialize":
        requested = (message.get("params") or {}).get("protocolVersion") or DEFAULT_PROTOCOL
        result = {
            "protocolVersion": requested,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
            "instructions": "Village gates. Use only when running /village:start.",
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = message.get("params") or {}
        name, args = params.get("name"), params.get("arguments") or {}
        if name not in HANDLERS:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {name}"}}
        try:
            payload, is_error = HANDLERS[name](args), False
        except Exception as exc:  # report tool failures to the model, keep serving
            payload, is_error = {"error": _error_text(exc)}, True
        result = {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}], "isError": is_error}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            reply = handle(message) if isinstance(message, dict) else None
        if reply is not None:
            sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
