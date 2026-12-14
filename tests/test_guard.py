"""Tests for the Village guard hooks. Run: python3 -m unittest discover -s tests"""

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


def make_repo(path):
    os.makedirs(path, exist_ok=True)
    subprocess.run(["git", "init", "-q", path], check=True)


class Base(unittest.TestCase):
    def setUp(self):
        # Not under the system temp dir: the guard treats temp folders as scratch space.
        self.tmp = tempfile.mkdtemp(prefix=".cvp-test-", dir=os.path.expanduser("~"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(os.path.realpath(self.tmp), "work")
        self.main = os.path.join(self.home, "payment-service")
        self.other = os.path.join(self.home, "order-service")
        self.ro = os.path.join(self.home, "shared-proto")
        self.outside = os.path.join(self.home, "not-listed")
        for p in (self.main, self.other, self.ro, self.outside):
            make_repo(p)
        os.makedirs(os.path.join(self.main, "src"))
        open(os.path.join(self.main, "src", "a.go"), "w").close()
        self.project = {
            "project": "demo",
            "protected_branches": ["main", "master", "release/*"],
            "repos": [
                {"name": "payment-service", "path": ".", "access": "write", "test_globs": ["**/*_test.go", "**/testdata/**"]},
                {"name": "order-service", "path": "../order-service", "access": "write", "test_globs": ["tests/**", "**/test_*.py"]},
                {"name": "shared-proto", "path": "../shared-proto", "access": "read"},
            ],
            "git": {"restricted_mode": "ask"},
        }
        self.write_config()
        self.set_active(False)
        self.branch = "agent/demo"

    def write_config(self):
        os.makedirs(os.path.join(self.main, ".code-village"), exist_ok=True)
        with open(os.path.join(self.main, ".code-village", "project.json"), "w") as f:
            json.dump(self.project, f)

    def set_active(self, active):
        with open(os.path.join(self.main, ".code-village", "state.json"), "w") as f:
            json.dump({"version": 1, "active": active}, f)

    def run_tool(self, tool, tool_input, cwd=None, agent=None, session=None):
        event = {"tool_name": tool, "tool_input": tool_input, "cwd": cwd or self.main}
        if session:
            event["session_id"] = session
        if agent:
            event["agent_type"] = agent
        return evaluate(event, project_dir=self.main, branch_of=lambda _d: self.branch)

    def bash(self, command, **kw):
        return self.run_tool("Bash", {"command": command}, **kw)

    def decision(self, result):
        return result and result["hookSpecificOutput"]["permissionDecision"]


class GitRules(Base):
    def assertAsk(self, command, **kw):
        self.assertEqual(self.decision(self.bash(command, **kw)), "ask", command)

    def assertAllowed(self, command, **kw):
        self.assertIsNone(self.bash(command, **kw), command)

    def assertDenied(self, command, **kw):
        self.assertEqual(self.decision(self.bash(command, **kw)), "deny", command)

    def test_read_only_git_is_allowed(self):
        for c in ["git status", "git diff --stat", "git log --oneline -n 5", "git show HEAD",
                  "git branch --show-current", "git branch -a", "git fetch origin"]:
            self.assertAllowed(c)

    def test_normal_work_is_allowed(self):
        for c in ['git add -A', 'git commit -m "feat(parser): add the key parser"', "git revert --no-edit abc1234",
                  "git switch -c agent/demo", "git checkout -b agent/x", "git checkout feature/x",
                  "git stash", "git restore --staged src/a.go", "git reset src/a.go", "git reset -- src/a.go",
                  "git clean -n", "git rebase --abort", "git merge --abort", "git branch feature/new",
                  'git commit -m "docs(readme): do not push or rebase"']:
            self.assertAllowed(c)

    def test_push_needs_ok(self):
        for c in ["git push", "git push origin agent/demo", "git -C ../order-service push",
                  "cd src && git push --force", "FOO=1 sudo git push", "echo $(git push)",
                  "git status && git push", "git status; git push"]:
            self.assertAsk(c)

    def test_history_rewrite_needs_ok(self):
        for c in ["git commit --amend --no-edit", "git rebase main", "git rebase -i HEAD~3",
                  "git reset --hard", "git reset --hard HEAD~1", "git reset HEAD~1", "git reset --soft abc1234",
                  "git filter-branch --tree-filter x", "git update-ref -d refs/heads/x"]:
            self.assertAsk(c)

    def test_deleting_needs_ok(self):
        for c in ["git branch -D old", "git branch -d old", "git branch --delete old", "git branch -m a b",
                  "git tag -d v1", "git clean -fdx", "git clean -f", "git checkout -- src/a.go",
                  "git checkout .", "git switch -C agent/demo", "git restore src/a.go",
                  "git stash drop", "git stash clear", "git worktree remove ../wt"]:
            self.assertAsk(c)

    def test_merge_into_protected_branch_needs_ok(self):
        self.branch = "main"
        self.assertAsk("git merge --no-ff agent/demo")
        self.branch = "release/1.2"
        self.assertAsk("git merge agent/demo")
        self.branch = "feature/payment-refund"
        self.assertAllowed("git merge --no-ff agent/demo")

    def test_pull_requests_are_always_denied(self):
        for c in ["gh pr create --fill", "gh pr merge 3", "gh pr", "glab mr create", "glab mr merge 2",
                  "hub pull-request", "gh api repos/o/r/pulls -f title=x",
                  "curl -X POST https://api.github.com/repos/o/r/pulls -d '{}'",
                  "glab api projects/1/merge_requests -X POST"]:
            self.assertDenied(c)

    def test_reading_pull_requests_is_allowed(self):
        for c in ["gh pr view 3", "gh pr list", "glab mr view 2", "curl https://api.github.com/repos/o/r/pulls"]:
            self.assertAllowed(c)

    def test_deny_mode_blocks_restricted(self):
        self.project["git"]["restricted_mode"] = "deny"
        self.write_config()
        self.assertDenied("git push")
        self.assertAllowed('git commit -m "fix(api): handle x"')

    def test_unparsable_command_falls_back(self):
        self.assertAsk('git push "unterminated')
        self.assertDenied("gh pr create 'oops")

    def test_outside_village_projects_guard_is_silent(self):
        event = {"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": self.outside}
        self.assertIsNone(evaluate(event, project_dir=None))


class CommitConvention(Base):
    def test_conventional_subjects_pass(self):
        for c in ['git commit -m "feat(refunds): reject duplicates"', 'git commit -am "fix(api): return 422 on empty key"',
                  'git commit -m"docs(readme): explain gates"', 'git commit --message="chore(deps): bump x"',
                  'git commit -m "refactor(store)!: rename Put to Save" -m "body"', 'git commit --amend --no-edit' and 'git status',
                  'git merge --abort', 'git commit']:
            self.assertIsNone(self.bash(c), c)

    def test_other_subjects_are_denied(self):
        for c in ['git commit -m "add parser"', 'git commit -m "feat: no scope"', 'git commit -m "Feat(api): capital type"',
                  'git commit -m "feature(api): wrong type"', 'git commit -m "village(step 1): old style"',
                  'git merge --no-ff agent/x -m "merge it"']:
            self.assertEqual(self.decision(self.bash(c)), "deny", c)

    def test_convention_can_be_turned_off(self):
        self.project["git"]["commit_convention"] = "none"
        self.write_config()
        self.assertIsNone(self.bash('git commit -m "whatever the team uses"'))


class PostmasterWorkflow(Base):
    """Every git command the skills tell the Postmaster to run must pass the guard."""

    def test_skill_commands_are_allowed(self):
        self.set_active(True)
        self.branch = "feature/demo"
        commands = [
            "git rev-parse --show-toplevel",
            "grep -qxF '.code-village/' .git/info/exclude || echo '.code-village/' >> .git/info/exclude",
            "git -C ../order-service switch -c feature/demo main",
            "git -C ../order-service switch feature/demo",
            "git -C ../order-service switch -c agent/idempotent-refunds",
            "git -C . add -A",
            'git -C . commit -m "feat(refunds): parse the idempotency key" -m "Rules: R1, E2" -m "Tests: T1 (4/4)" -m "Reviewed-by: village:reviewer (APPROVE)" -m "Village-Step: 1"',
            "git -C ../order-service revert --no-edit 1a2b3c4",
            "git -C . switch feature/demo",
            'git -C . merge --no-ff agent/idempotent-refunds -m "chore(merge): merge agent/idempotent-refunds into feature/demo"',
            "git -C . merge --abort",
            "git diff feature/demo...HEAD",
            "git show 1a2b3c4 --stat",
        ]
        for c in commands:
            self.assertIsNone(self.bash(c), c)

    def test_postmaster_records_are_writable_during_a_run(self):
        self.set_active(True)
        for f in ["state.json", "decisions.md", "qa-log.md", "steps/step-01.md", "HANDOVER.md"]:
            self.assertIsNone(self.run_tool("Write", {"file_path": os.path.join(self.main, ".code-village", f), "content": "x"}), f)


class ScopeRules(Base):
    def write(self, path, agent=None, cwd=None):
        return self.run_tool("Write", {"file_path": path, "content": "x"}, agent=agent, cwd=cwd)

    def test_main_session_may_edit_when_no_run_is_active(self):
        self.assertIsNone(self.write("src/a.go"))

    def test_postmaster_writes_only_records_during_a_run(self):
        self.set_active(True)
        self.assertEqual(self.decision(self.write("src/a.go")), "deny")
        self.assertIsNone(self.write(".code-village/plan.md"))

    def test_coder_writes_code_not_tests(self):
        self.set_active(True)
        self.assertIsNone(self.write("src/a.go", agent="village:coder"))
        self.assertIsNone(self.write(os.path.join(self.other, "app", "svc.py"), agent="village:coder"))
        self.assertEqual(self.decision(self.write("src/a_test.go", agent="village:coder")), "deny")

    def test_tester_writes_only_tests(self):
        self.set_active(True)
        self.assertIsNone(self.write("src/a_test.go", agent="village:tester"))
        self.assertIsNone(self.write("src/testdata/case.json", agent="village:tester"))
        self.assertIsNone(self.write(os.path.join(self.other, "tests", "test_refund.py"), agent="village:tester"))
        self.assertEqual(self.decision(self.write("src/a.go", agent="village:tester")), "deny")

    def test_read_only_agents_write_only_their_reports(self):
        for agent in ["village:reviewer", "village:planner", "village:context", "village:evaluator", "village:explainer"]:
            self.assertEqual(self.decision(self.write("src/a.go", agent=agent)), "deny", agent)
            self.assertEqual(self.decision(self.write(os.path.join(self.other, "x.py"), agent=agent)), "deny", agent)
            self.assertIsNone(self.write(".code-village/reports/step-03/review-1.md", agent=agent), agent)

    def test_read_only_and_unlisted_repos_are_protected(self):
        self.assertEqual(self.decision(self.write(os.path.join(self.ro, "api.proto"), agent="village:coder")), "deny")
        self.assertEqual(self.decision(self.write(os.path.join(self.outside, "x.go"), agent="village:coder")), "deny")
        self.assertIsNone(self.write(os.path.join(tempfile.gettempdir(), "scratch.txt"), agent="village:coder"))

    def test_edit_and_notebook_tools_are_checked_too(self):
        r = self.run_tool("Edit", {"file_path": os.path.join(self.ro, "a"), "old_string": "a", "new_string": "b"})
        self.assertEqual(self.decision(r), "deny")
        r = self.run_tool("NotebookEdit", {"notebook_path": os.path.join(self.ro, "n.ipynb")})
        self.assertEqual(self.decision(r), "deny")

    def test_git_writes_in_read_only_or_unlisted_repos_are_denied(self):
        self.assertEqual(self.decision(self.bash("git -C ../shared-proto commit -m x")), "deny")
        self.assertEqual(self.decision(self.bash("cd ../shared-proto && git add .")), "deny")
        self.assertEqual(self.decision(self.bash("git -C ../not-listed commit -m x")), "deny")
        self.assertIsNone(self.bash("git -C ../shared-proto log --oneline"))
        self.assertIsNone(self.bash('git -C ../order-service commit -m "fix(orders): x"'))


class HookProcess(Base):
    def test_entry_point_prints_json_decision(self):
        event = {"tool_name": "Bash", "tool_input": {"command": "gh pr create"}, "cwd": self.main}
        out = subprocess.run([sys.executable, os.path.join(ROOT, "hooks", "guard.py")], input=json.dumps(event),
                             capture_output=True, text=True, env={**os.environ, "CLAUDE_PROJECT_DIR": self.main})
        self.assertEqual(out.returncode, 0)
        self.assertEqual(json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_entry_point_is_silent_when_nothing_applies(self):
        event = {"tool_name": "Bash", "tool_input": {"command": "ls"}, "cwd": self.main}
        out = subprocess.run([sys.executable, os.path.join(ROOT, "hooks", "guard.py")], input=json.dumps(event),
                             capture_output=True, text=True, env={**os.environ, "CLAUDE_PROJECT_DIR": self.main})
        self.assertEqual((out.returncode, out.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()


class GuardEntryPointTests(Base):
    """hooks/guard.py must not fail open when Python is too old or the guard cannot load."""

    def run_entry(self, script, env_extra, cwd):
        event = {"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": cwd}
        env = dict(os.environ, CLAUDE_PROJECT_DIR=cwd, **env_extra)
        proc = subprocess.run([sys.executable, script], input=json.dumps(event), capture_output=True, text=True, env=env)
        self.assertEqual(proc.returncode, 0)
        return json.loads(proc.stdout) if proc.stdout.strip() else None

    def test_too_old_python_asks_for_everything_inside_a_project(self):
        out = self.run_entry(os.path.join(ROOT, "hooks", "guard.py"), {"VILLAGE_GUARD_MIN_PY": "99.0"}, self.main)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertIn("not running", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_too_old_python_stays_silent_outside_a_project(self):
        outside = tempfile.mkdtemp(prefix=".cvp-out-", dir=os.path.expanduser("~"))
        self.addCleanup(shutil.rmtree, outside, True)
        self.assertIsNone(self.run_entry(os.path.join(ROOT, "hooks", "guard.py"), {"VILLAGE_GUARD_MIN_PY": "99.0"}, outside))

    def test_a_guard_that_cannot_load_asks_instead_of_allowing(self):
        lonely = tempfile.mkdtemp(prefix=".cvp-guard-", dir=os.path.expanduser("~"))
        self.addCleanup(shutil.rmtree, lonely, True)
        shutil.copy(os.path.join(ROOT, "hooks", "guard.py"), lonely)  # no village_guard package next to it
        out = self.run_entry(os.path.join(lonely, "guard.py"), {}, self.main)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertIn("could not load", out["hookSpecificOutput"]["permissionDecisionReason"])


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
        for command in ("git commit -m 'feat(x): y'", "git checkout -b x", "git branch new-one", "git reset --hard"):
            self.assertEqual(self.decision(self.bash(command, session=self.ME)), "deny", command)
        for command in ("git log --author=alice", "git branch -a", "git branch", "git diff HEAD~1", "git fetch origin pull/1/head:refs/village/pr-1"):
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
