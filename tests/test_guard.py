"""Tests for the Village guard: a session that is explaining does not change the code. Nothing else is guarded."""

import json
import os
import time
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hooks"))

from village_guard import evaluate  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        # Not under the system temp dir: the guard lets temp folders be written.
        self.tmp = tempfile.mkdtemp(prefix=".cvp-test-", dir=os.path.expanduser("~"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.main = os.path.join(os.path.realpath(self.tmp), "payment-service")
        os.makedirs(os.path.join(self.main, "src"))
        subprocess.run(["git", "init", "-q", self.main], check=True)
        open(os.path.join(self.main, "src", "a.go"), "w").close()
        os.makedirs(os.path.join(self.main, ".code-village"))
        with open(os.path.join(self.main, ".code-village", "project.json"), "w") as f:
            json.dump({"project": "demo", "repos": [{"name": "payment-service", "path": ".", "access": "read"}]}, f)

    def run_tool(self, tool, tool_input, cwd=None, session=None):
        event = {"tool_name": tool, "tool_input": tool_input, "cwd": cwd or self.main}
        if session:
            event["session_id"] = session
        return evaluate(event, project_dir=self.main)

    def bash(self, command, **kw):
        return self.run_tool("Bash", {"command": command}, **kw)

    def decision(self, result):
        return result and result["hookSpecificOutput"]["permissionDecision"]


class NotExplainingTests(Base):
    """Outside an explanation the guard has no opinion: Village does not police your work."""

    def test_no_opinion_without_an_explanation(self):
        for command in ("git commit -m 'wip'", "git push", "git reset --hard", "gh pr create", "rm -rf build"):
            self.assertIsNone(self.bash(command), command)
        self.assertIsNone(self.run_tool("Write", {"file_path": os.path.join(self.main, "src", "a.go"), "content": "x"}))

    def test_no_opinion_outside_village(self):
        outside = tempfile.mkdtemp(prefix=".cvp-out-", dir=os.path.expanduser("~"))
        self.addCleanup(shutil.rmtree, outside, True)
        self.assertIsNone(evaluate({"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": outside}))


class EntryPointTests(Base):
    def run_entry(self, script, event, env_extra=None):
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.main, **(env_extra or {}))
        proc = subprocess.run([sys.executable, script], input=json.dumps(event), capture_output=True, text=True, env=env)
        self.assertEqual(proc.returncode, 0)
        return json.loads(proc.stdout) if proc.stdout.strip() else None

    def lock(self, session="3f1c2a9e-0b7d-4c55-9e21-7a0e6b1d2c3f"):
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "explain.py"), "--dir", self.main, "start", "x", "--request", "x",
                        "--session", session], check=True, capture_output=True)

    def test_prints_a_deny_for_a_session_that_is_explaining(self):
        self.lock()
        event = {"tool_name": "Bash", "tool_input": {"command": "git commit -m x"}, "cwd": self.main, "session_id": "3f1c2a9e-0b7d-4c55-9e21-7a0e6b1d2c3f"}
        self.assertEqual(self.run_entry(os.path.join(ROOT, "hooks", "guard.py"), event)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_too_old_python_or_a_broken_install_stays_silent(self):
        self.lock()
        event = {"tool_name": "Bash", "tool_input": {"command": "git commit -m x"}, "cwd": self.main, "session_id": "3f1c2a9e-0b7d-4c55-9e21-7a0e6b1d2c3f"}
        self.assertIsNone(self.run_entry(os.path.join(ROOT, "hooks", "guard.py"), event, {"VILLAGE_GUARD_MIN_PY": "99.0"}))
        lonely = tempfile.mkdtemp(prefix=".cvp-guard-", dir=os.path.expanduser("~"))
        self.addCleanup(shutil.rmtree, lonely, True)
        shutil.copy(os.path.join(ROOT, "hooks", "guard.py"), lonely)  # no village_guard package next to it
        self.assertIsNone(self.run_entry(os.path.join(lonely, "guard.py"), event))


class ExplainModeTests(Base):
    """/village:explain locks only the session that explains; other sessions keep working."""

    ME, OTHER = "3f1c2a9e-0b7d-4c55-9e21-7a0e6b1d2c3f", "8a2b4c6d-1e3f-4a5b-8c7d-9e0f1a2b3c4d"

    def explain(self, *args):
        return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "explain.py"), "--dir", self.main, *args],
                              capture_output=True, text=True, check=True).stdout

    def write_code(self, session):
        return self.run_tool("Write", {"file_path": os.path.join(self.main, "src", "a.go"), "content": "x"}, session=session)

    def test_only_the_explaining_session_is_read_only(self):
        self.assertIn("read-only for this session", self.explain("start", "alice-dlq", "--request", "x", "--session", self.ME))
        out = self.write_code(self.ME)
        self.assertEqual(self.decision(out), "deny")
        self.assertIn("other sessions can still change code", out["hookSpecificOutput"]["permissionDecisionReason"])
        record = os.path.join(self.main, ".code-village", "explain", "alice-dlq", "notes.json")
        self.assertIsNone(self.run_tool("Write", {"file_path": record, "content": "{}"}, session=self.ME))
        self.assertIsNone(self.write_code(self.OTHER), "another Claude Code session on the same repo keeps coding")
        self.assertIsNone(self.bash("git commit -m 'feat(x): y'", session=self.OTHER))

    def test_git_writes_are_denied_reads_are_not(self):
        self.explain("start", "alice-dlq", "--request", "x", "--session", self.ME)
        for command in ("git commit -m 'feat(x): y'", "git checkout -b x", "git branch new-one", "git reset --hard", "git -C . push",
                        "git stash", "git tag v1", "git add -A", "git switch main"):
            self.assertEqual(self.decision(self.bash(command, session=self.ME)), "deny", command)
        for command in ("git log --author=alice", "git branch -a", "git branch", "git diff HEAD~1", "git fetch origin pull/1/head:refs/village/pr-1",
                        "git show HEAD:src/a.go", "git blame src/a.go", "git status", "git stash list", "git branch --show-current", "ls && git log -3"):
            self.assertIsNone(self.bash(command, session=self.ME), command)

    def test_finishing_lifts_the_lock(self):
        self.explain("start", "alice-dlq", "--request", "x", "--session", self.ME)
        self.explain("finish", "alice-dlq")
        self.assertIsNone(self.write_code(self.ME))

    def test_a_forgotten_lock_lapses(self):
        self.explain("start", "alice-dlq", "--request", "x", "--session", self.ME)
        lock = os.path.join(self.main, ".code-village", "explain", "locks", self.ME + ".json")
        with open(lock, "w") as f:
            json.dump({"slug": "alice-dlq", "since": time.time() - 3 * 3600}, f)
        self.assertIsNone(self.write_code(self.ME), "an explanation interrupted hours ago no longer locks")

    def test_without_a_session_id_every_session_is_locked_for_a_while(self):
        out = self.explain("start", "alice-dlq", "--request", "x", "--session", "${CLAUDE_SESSION_ID}")
        self.assertIn("every session on this repo (for at most 30 minutes)", out)
        self.assertEqual(self.decision(self.write_code(self.OTHER)), "deny")
        lock = os.path.join(self.main, ".code-village", "explain", "locks", "any.json")
        with open(lock, "w") as f:
            json.dump({"slug": "alice-dlq", "since": time.time() - 31 * 60}, f)
        self.assertIsNone(self.write_code(self.OTHER))

class HookCommandTests(unittest.TestCase):
    """The PreToolUse command in hooks.json never exits with an error: exit 2 would block the command,
    any other code shows "hook failed". When the guard cannot run, it says why instead."""

    def setUp(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json")) as f:
            self.command = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        self.event = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git status"}, "cwd": tempfile.gettempdir()})

    def run_hook(self, plugin_root, path=None):
        env = {**os.environ, "CLAUDE_PLUGIN_ROOT": plugin_root}
        if path is not None:
            env["PATH"] = path
        return subprocess.run(["/bin/sh", "-c", self.command], input=self.event, capture_output=True, text=True, env=env)

    def test_a_session_opened_before_an_update_is_told_to_restart(self):
        out = self.run_hook("/nonexistent/village/0.1.0")
        self.assertEqual(out.returncode, 0)
        self.assertIn("Restart Claude Code", json.loads(out.stdout)["systemMessage"])

    def test_no_python_says_so_without_failing(self):
        empty = tempfile.mkdtemp(prefix="cvp-nopy-")
        self.addCleanup(shutil.rmtree, empty, True)
        out = self.run_hook(ROOT, path=empty)
        self.assertEqual(out.returncode, 0)
        self.assertIn("needs Python 3.10+", json.loads(out.stdout)["systemMessage"])

    def test_the_guard_runs_normally(self):
        out = self.run_hook(ROOT)
        self.assertEqual((out.returncode, out.stdout), (0, ""), "outside Village the guard has no opinion")

    def test_the_guard_never_exits_with_an_error(self):
        for raw in (b"\xff\xfe not json", b"[1, 2]", b""):
            out = subprocess.run([sys.executable, os.path.join(ROOT, "hooks", "guard.py")], input=raw, capture_output=True)
            self.assertEqual(out.returncode, 0, raw)
