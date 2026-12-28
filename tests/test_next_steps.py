"""Tests for tools/next_steps.py: setting Village up, other repos, the language, the "what next" card."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "next_steps.py")


def git_repo(path):
    os.makedirs(path, exist_ok=True)
    subprocess.run(["git", "-C", path, "init", "-q", "-b", "main"], check=True)
    subprocess.run(["git", "-C", path, "-c", "user.name=a", "-c", "user.email=a@b", "commit", "-q", "--allow-empty", "-m", "init"], check=True)


class NextStepsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="cvp-next-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = os.path.join(self.tmp, "shop-api")
        git_repo(self.root)

    def run_tool(self, *args, stdin=None, cwd=None):
        return subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, input=stdin, cwd=cwd or self.root,
                              env={**os.environ, "CLAUDE_PROJECT_DIR": ""})

    def project(self):
        with open(os.path.join(self.root, ".code-village", "project.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_not_set_up(self):
        self.assertIn("Next: /village:explain <what>", self.run_tool("show").stdout)
        self.assertEqual(self.run_tool("hook", stdin=json.dumps({"cwd": self.root})).stdout, "", "silent outside Village")

    def test_setup_needs_no_questions_and_changes_nothing_in_the_repo(self):
        out = self.run_tool("setup", "--language", "Tiếng Việt")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("nothing in the repo changes", out.stdout)
        data = self.project()
        self.assertEqual((data["repos"], data["language"]["explain"]), ([{"name": "shop-api", "path": ".", "access": "read"}], "Tiếng Việt"))
        self.assertNotIn("style", data)
        with open(os.path.join(self.root, ".git", "info", "exclude")) as f:
            self.assertIn(".code-village/", f.read().splitlines())
        self.assertEqual(subprocess.run(["git", "-C", self.root, "status", "--porcelain"], capture_output=True, text=True).stdout, "")
        self.assertNotIn("Set up Village", self.run_tool("setup").stdout, "an existing setup is kept")
        self.assertEqual(self.run_tool("explain-setup").returncode, 0, "the 0.12 name still works")

    def test_other_repos_and_the_language(self):
        self.run_tool("setup")
        git_repo(os.path.join(self.tmp, "inventory-worker"))
        self.assertIn("added inventory-worker (../inventory-worker), read-only", self.run_tool("add-repo", "inventory-worker", "../inventory-worker").stdout)
        self.assertIn("already listed", self.run_tool("add-repo", "worker", "../inventory-worker").stderr)
        os.makedirs(os.path.join(self.tmp, "not-git"))
        self.assertIn("is not a git repo", self.run_tool("add-repo", "x", "../not-git").stderr)
        self.assertEqual([r["access"] for r in self.project()["repos"]], ["read", "read"])
        self.run_tool("language", "Français")
        self.assertEqual(self.project()["language"]["explain"], "Français")
        card = self.run_tool("show").stdout
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json")) as f:
            version = json.load(f)["version"]
        self.assertTrue(card.startswith(f"Village {version} · shop-api, inventory-worker"), card)
        self.assertIn("/village:explain the <name> flow", card)
        self.assertIn("/village:explain the big picture", card, "new here: start with the whole codebase")
        os.makedirs(os.path.join(self.root, ".code-village", "explain", "overview"))
        with open(os.path.join(self.root, ".code-village", "explain", "overview", "selection.json"), "w") as f:
            json.dump({"kind": "overview"}, f)
        self.assertNotIn("big picture", self.run_tool("show").stdout, "already explained")
        self.assertNotIn("/village:start", card)
        hook = json.loads(self.run_tool("hook", stdin=json.dumps({"cwd": self.root})).stdout)
        self.assertIn("/village:explain <what>", hook["systemMessage"])

    def test_outside_a_git_repo(self):
        plain = os.path.join(self.tmp, "plain")
        os.makedirs(plain)
        self.assertIn("not a git repo", self.run_tool("setup", cwd=plain).stderr)


if __name__ == "__main__":
    unittest.main()
