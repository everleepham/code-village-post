"""Shared helpers for the Village hub and MCP server (standard library only)."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Optional

DEFAULT_PORT = 7788
HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_ROOT = os.path.dirname(HERE)


def village_home() -> str:
    """Per-user folder for the hub token, project registry and log."""
    home = os.environ.get("VILLAGE_HOME") or os.path.join(os.path.expanduser("~"), ".code-village")
    os.makedirs(home, mode=0o700, exist_ok=True)
    return home


def port() -> int:
    try:
        return int(os.environ.get("VILLAGE_PORT", DEFAULT_PORT))
    except ValueError:
        return DEFAULT_PORT


def token_path() -> str:
    return os.path.join(village_home(), "token")


def load_or_create_token() -> str:
    path = token_path()
    try:
        with open(path, encoding="utf-8") as handle:
            token = handle.read().strip()
        if len(token) >= 32:
            return token
    except OSError:
        pass
    token = secrets.token_urlsafe(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(token)
    return token


def project_id(root: str) -> str:
    return hashlib.sha1(os.path.realpath(root).encode("utf-8")).hexdigest()[:10]


def base_url() -> str:
    return f"http://127.0.0.1:{port()}"


def dashboard_url(token: str, root: Optional[str] = None, explain: str = "") -> str:
    url = f"{base_url()}/?t={token}" + (f"&view=explain&slug={explain}" if explain else "")
    return url + (f"#p-{project_id(root)}" if root else "")


def call(method: str, path: str, body: Any = None, timeout: float = 10.0) -> Any:
    """Call the hub's JSON API. Raises OSError/HTTPError on failure."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(
        base_url() + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json", "X-Village-Token": load_or_create_token()},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8") or "null")


def hub_alive() -> bool:
    try:
        return bool(call("GET", "/api/health", timeout=1.5).get("ok"))
    except (OSError, ValueError, urllib.error.URLError):
        return False


def ensure_hub(wait_seconds: float = 6.0) -> bool:
    """Start the hub in the background if it is not running. Returns True when it answers."""
    if hub_alive():
        return True
    load_or_create_token()
    log = open(os.path.join(village_home(), "hub.log"), "ab")
    kwargs = {"stdout": log, "stderr": log, "stdin": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen([sys.executable, os.path.join(HERE, "hub.py")], **kwargs)
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        if hub_alive():
            return True
        time.sleep(0.2)
    return False
