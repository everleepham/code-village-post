"""Tests for tools/next_steps.py: the three ways of working and the 'what to type next' card."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "next_steps.py")


class NextStepsTests(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cvp-next-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        git = lambda *a: subprocess.run(["git", "-C", self.root, "-c", "user.name=a", "-c", "user.email=a@b", *a], check=True, capture_output=True)
        git("init", "-q", "-b", "dev")
        git("commit", "-q", "--allow-empty", "-m", "init")

    def run_tool(self, *args, stdin=None):
        return subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, input=stdin, cwd=self.root,
                              env={**os.environ, "CLAUDE_PROJECT_DIR": self.root})

    def project(self, **extra):
        os.makedirs(os.path.join(self.root, ".code-village"), exist_ok=True)
        data = {"project": "automation", "feature_branch": "feature/automation", "base_branch": "dev",
                "repos": [{"name": "automation", "path": ".", "access": "write"}], **extra}
        with open(os.path.join(self.root, ".code-village", "project.json"), "w") as f:
            json.dump(data, f)

    def state(self, **data):
        with open(os.path.join(self.root, ".code-village", "state.json"), "w") as f:
            json.dump(data, f)

    def test_not_set_up(self):
        self.assertIn("Next: /village:init", self.run_tool("show").stdout)
        self.assertEqual(self.run_tool("hook", stdin=json.dumps({"cwd": self.root})).stdout, "", "silent outside Village")

    def test_learn_shows_the_missing_branch_then_start(self):
        self.project(style="learn")
        card = self.run_tool("show").stdout
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json")) as f:
            version = json.load(f)["version"]
        self.assertTrue(card.startswith(f"Village {version} · Write code + explain · automation"), card)
        self.assertIn("1. git switch -c feature/automation dev", card)
        self.assertIn("2. /village:start <what you want built>", card)
        subprocess.run(["git", "-C", self.root, "branch", "feature/automation"], check=True)
        card = self.run_tool("show").stdout
        self.assertNotIn("git switch", card)
        self.assertIn("1. /village:start", card)
        self.assertLessEqual(len(card.splitlines()), 8, "short enough to read at a glance")

    def test_a_running_task_says_where_it_stands(self):
        self.project(style="fast")
        self.state(active=True, task="add-retry", phase="step", step={"current": 2, "total": 4}, gate={"open": True})
        card = self.run_tool("show").stdout
        self.assertIn("Task: add-retry · now: step 2 of 4", card)
        self.assertIn("A letter is waiting for you.", card)
        hook = json.loads(self.run_tool("hook", stdin=json.dumps({"cwd": self.root})).stdout)
        self.assertIn("a letter is waiting for you in task 'add-retry'", hook["systemMessage"])

    def test_old_projects_without_a_style(self):
        self.project()
        self.assertIn("Write code + explain", self.run_tool("show").stdout)
        self.project(repos=[{"name": "automation", "path": ".", "access": "read"}])
        self.assertIn("Explain only", self.run_tool("show").stdout)

    def test_switching_the_way_of_working(self):
        self.project(repos=[{"name": "automation", "path": ".", "access": "read"}, {"name": "worker", "path": "../worker", "access": "read"}])
        out = self.run_tool("set-style", "fast")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("Village may not change any repo yet", out.stdout)
        out = self.run_tool("set-style", "fast", "--write", "automation")
        self.assertIn("/village:start", out.stdout)
        with open(os.path.join(self.root, ".code-village", "project.json")) as f:
            data = json.load(f)
        self.assertEqual((data["style"], data["mode"]), ("fast", "light"))
        self.assertEqual([r["access"] for r in data["repos"]], ["write", "read"])
        self.assertIn("not a repo of this project: nope", self.run_tool("set-style", "learn", "--write", "nope").stderr)
        self.assertEqual(self.run_tool("set-style", "explain", "--write", "worker").returncode, 2)
        self.assertIn("/village:explain the <name> flow", self.run_tool("set-style", "explain").stdout)
        hook = json.loads(self.run_tool("hook", stdin="{}").stdout)
        self.assertRegex(hook["systemMessage"], r"^Village \d+\.\d+\.\d+ \(Explain only\): next, /village:explain <what>")

    def test_explain_setup_needs_no_questions(self):
        out = self.run_tool("explain-setup", "--language", "Tiếng Việt")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("nothing in the repo changes", out.stdout)
        with open(os.path.join(self.root, ".code-village", "project.json"), encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual((data["style"], data["repos"][0]["access"], data["language"]["explain"]), ("explain", "read", "Tiếng Việt"))
        with open(os.path.join(self.root, ".git", "info", "exclude")) as f:
            self.assertIn(".code-village/", f.read().splitlines())
        again = self.run_tool("explain-setup")
        self.assertNotIn("Set up Village", again.stdout, "an existing setup is kept")
        self.assertEqual(subprocess.run(["git", "-C", self.root, "status", "--porcelain"], capture_output=True, text=True).stdout, "")


if __name__ == "__main__":
    unittest.main()
