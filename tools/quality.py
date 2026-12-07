#!/usr/bin/env python3
"""Compact quality report for one repo: secret scan of the task diff plus the
Go or Python linters that happen to be installed.

Used by the reviewer (every step) and the evaluator. Read-only: it never fixes
or formats anything. Missing tools are reported as skipped, not as failures.
Output is short Markdown by default (to save context), or JSON with --json.

    python3 quality.py --repo ../order-service --lang python --base feature/x
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
from typing import Dict, List, Optional

TIMEOUT = 180

SECRET_PATTERNS = [
    ("AWS access key", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("private key", re.compile(r"-----BEGIN (RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("hard-coded credential", re.compile(
        r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)\b"
        r"\s*[:=]\s*[\"'][^\"'\s]{8,}[\"']")),
]


def run(cmd: List[str], cwd: str) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT)


def git(repo: str, *args: str) -> str:
    out = run(["git", *args], repo)
    return out.stdout if out.returncode == 0 else ""


def resolve_base(repo: str, base: Optional[str]) -> str:
    if base and git(repo, "rev-parse", "--verify", "--quiet", base + "^{commit}").strip():
        merge_base = git(repo, "merge-base", base, "HEAD").strip()
        return merge_base or base
    return "HEAD"


def changed_files(repo: str, base: str) -> List[str]:
    files = set(git(repo, "diff", "--name-only", base).split())
    files |= set(git(repo, "ls-files", "--others", "--exclude-standard").split())
    return sorted(f for f in files if os.path.isfile(os.path.join(repo, f)))


def mask(value: str) -> str:
    return value[:4] + "…" + value[-2:] if len(value) > 8 else "…"


def scan_secrets(diff_text: str) -> List[str]:
    """Find likely secrets in the added lines of a unified diff (values masked)."""
    findings, current, line_no = [], "?", 0
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
            continue
        hunk = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)", line)
        if hunk:
            line_no = int(hunk.group(1)) - 1
            continue
        if line.startswith("+"):
            line_no += 1
            for label, pattern in SECRET_PATTERNS:
                m = pattern.search(line)
                if m:
                    findings.append(f"{current}:{line_no}: {label} ({mask(m.group(0))})")
        elif not line.startswith("-"):
            line_no += 1
    return findings


def untracked_as_diff(repo: str) -> str:
    parts = []
    for f in git(repo, "ls-files", "--others", "--exclude-standard").split():
        try:
            with open(os.path.join(repo, f), encoding="utf-8", errors="ignore") as handle:
                lines = handle.read(500_000).splitlines()
        except OSError:
            continue
        parts.append(f"+++ b/{f}\n@@ -0,0 +1,{len(lines)} @@\n" + "\n".join("+" + l for l in lines))
    return "\n".join(parts)


def tool(name: str, cmd: List[str], repo: str, ok_codes=(0,), parse=None) -> Dict:
    exe = shutil.which(cmd[0])
    if not exe:
        return {"tool": name, "status": "skipped", "note": f"{cmd[0]} not installed", "findings": []}
    try:
        out = run(cmd, repo)
    except subprocess.TimeoutExpired:
        return {"tool": name, "status": "error", "note": f"timed out after {TIMEOUT}s", "findings": []}
    text = (out.stdout + "\n" + out.stderr).strip()
    lines = parse(text) if parse else [l for l in text.splitlines() if l.strip()]
    if out.returncode in ok_codes and not lines:
        return {"tool": name, "status": "ok", "findings": []}
    return {"tool": name, "status": "findings" if lines else "error", "findings": lines or [text[:300]]}


def go_checks(repo: str, files: List[str]) -> List[Dict]:
    go_files = [f for f in files if f.endswith(".go")]
    checks = []
    if go_files:
        checks.append(tool("gofmt", ["gofmt", "-l", *go_files], repo))
    if not os.path.isfile(os.path.join(repo, "go.mod")):
        return checks + [{"tool": "go vet / staticcheck / gosec", "status": "skipped", "note": "no go.mod at repo root", "findings": []}]
    checks.append(tool("go vet", ["go", "vet", "./..."], repo))
    checks.append(tool("staticcheck", ["staticcheck", "./..."], repo))
    checks.append(tool("gosec", ["gosec", "-quiet", "-fmt", "text", "./..."], repo,
                       parse=lambda t: [l for l in t.splitlines() if re.match(r"^\[.+:\d+\]", l.strip())]))
    return checks


def _has_mypy_config(repo: str) -> bool:
    if os.path.isfile(os.path.join(repo, "mypy.ini")) or os.path.isfile(os.path.join(repo, ".mypy.ini")):
        return True
    for name, marker in (("pyproject.toml", "[tool.mypy]"), ("setup.cfg", "[mypy]")):
        try:
            with open(os.path.join(repo, name), encoding="utf-8") as handle:
                if marker in handle.read():
                    return True
        except OSError:
            pass
    return False


def python_checks(repo: str, files: List[str]) -> List[Dict]:
    py_files = [f for f in files if f.endswith(".py")]
    if not py_files:
        return [{"tool": "python linters", "status": "skipped", "note": "no changed .py files", "findings": []}]
    checks = [tool("ruff", ["ruff", "check", "--no-fix", "--output-format", "concise", *py_files], repo,
                   parse=lambda t: [l for l in t.splitlines() if re.match(r"^.+:\d+:\d+: ", l)])]
    checks.append(tool("bandit", ["bandit", "-q", "-ll", "-f", "custom", "--msg-template",
                                  "{relpath}:{line}: {test_id} {severity} {msg}", *py_files], repo,
                       parse=lambda t: [l for l in t.splitlines() if re.match(r"^.+:\d+: B\d+", l)]))
    if _has_mypy_config(repo):
        checks.append(tool("mypy", ["mypy", *py_files], repo,
                           parse=lambda t: [l for l in t.splitlines() if ": error:" in l]))
    return checks


def report(repo: str, lang: str, base: Optional[str]) -> Dict:
    repo = os.path.realpath(repo)
    resolved = resolve_base(repo, base)
    files = changed_files(repo, resolved)
    diff = git(repo, "diff", "--unified=0", resolved) + "\n" + untracked_as_diff(repo)
    secrets = scan_secrets(diff)
    checks = [{"tool": "secret scan", "status": "findings" if secrets else "ok", "findings": secrets}]
    if lang == "go":
        checks += go_checks(repo, files)
    elif lang == "python":
        checks += python_checks(repo, files)
    return {"repo": repo, "lang": lang, "base": resolved, "changed_files": len(files), "checks": checks}


def to_markdown(data: Dict, limit: int) -> str:
    out = [f"## Quality: {os.path.basename(data['repo'])} ({data['lang']}), {data['changed_files']} changed files vs {data['base'][:12]}",
           "| Tool | Status | Findings |", "|---|---|---|"]
    for c in data["checks"]:
        out.append(f"| {c['tool']} | {c['status']}{(' (' + c['note'] + ')') if c.get('note') else ''} | {len(c['findings'])} |")
    for c in data["checks"]:
        if c["findings"]:
            out.append(f"\n**{c['tool']}**")
            out += [f"- {f}" for f in c["findings"][:limit]]
            if len(c["findings"]) > limit:
                out.append(f"- … {len(c['findings']) - limit} more")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", default=".")
    parser.add_argument("--lang", default="", help="go | python | other")
    parser.add_argument("--base", default=None, help="branch or commit the task started from")
    parser.add_argument("--max", type=int, default=15, help="findings shown per tool")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    data = report(args.repo, args.lang.lower(), args.base)
    print(json.dumps(data, indent=2) if args.json else to_markdown(data, args.max))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
