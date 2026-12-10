"""Tests for tools/explain.py and the map tool's --map option (/village:explain records)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALICE = ["-c", "user.name=Alice Nguyen", "-c", "user.email=12345+alicen@users.noreply.github.com"]


def make_demo(root):
    """A repo with one commit by Bob, then two by Alice (GitHub login alicen)."""
    def git(*args, who=("-c", "user.name=Bob Tran", "-c", "user.email=bob@x")):
        subprocess.run(["git", "-C", root, *who, *args], check=True, capture_output=True)
    git("init", "-q", "-b", "main")
    os.makedirs(os.path.join(root, "src"))
    with open(os.path.join(root, "src", "consumer.ts"), "w") as f:
        f.write("export function consume() {\n  msg.nak();\n}\n")
    git("add", "-A"); git("commit", "-qm", "feat: consumer")
    with open(os.path.join(root, "src", "dlq.ts"), "w") as f:
        f.write("export const toDlq = () => {};\n")
    git("add", "-A"); git("commit", "-qm", "feat(dlq): add a dead letter queue", who=ALICE)
    with open(os.path.join(root, "src", "consumer.ts"), "w") as f:
        f.write("export function consume() {\n  if (tries >= 5) toDlq();\n  else msg.nak();\n}\n")
    git("commit", "-qam", "feat(consumer): send to the DLQ after 5 tries", who=ALICE)
    os.makedirs(os.path.join(root, ".code-village"))
    with open(os.path.join(root, ".code-village", "project.json"), "w") as f:
        json.dump({"project": "jetstream-lib", "repos": [{"name": "jetstream-lib", "path": ".", "access": "write"}]}, f)


class ExplainToolTests(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix=".cvp-explain-", dir=os.path.expanduser("~")))
        self.addCleanup(shutil.rmtree, self.root, True)
        make_demo(self.root)
        self.dir = os.path.join(self.root, ".code-village", "explain", "alice-dlq")

    def run_tool(self, tool, *args):
        return subprocess.run([sys.executable, os.path.join(ROOT, "tools", tool), "--dir", self.root, *args], capture_output=True, text=True)

    def explain(self, *args):
        return self.run_tool("explain.py", *args)

    def map(self, *args):
        return self.run_tool("map.py", "--map", ".code-village/explain/alice-dlq/map.json", *args)

    def read(self, name):
        with open(os.path.join(self.dir, name)) as f:
            return json.load(f)

    def test_start_and_finish_toggle_read_only_mode(self):
        marker = os.path.join(self.root, ".code-village", "explain", "ACTIVE")
        self.assertEqual(self.explain("start", "alice-dlq", "--request", "explain what @alicen added").returncode, 0)
        with open(marker) as f:
            self.assertEqual(f.read(), "alice-dlq")
        self.explain("finish", "alice-dlq")
        self.assertFalse(os.path.exists(marker))

    def test_select_by_login_finds_only_their_commits(self):
        self.explain("start", "alice-dlq", "--request", "explain what @alicen added")
        out = self.explain("select", "alice-dlq", "--author", "@alicen", "--since", "30 days ago")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("2 commit(s) by Alice Nguyen", out.stdout)
        sel = self.read("selection.json")
        self.assertEqual(sel["kind"], "author")
        self.assertEqual([c["subject"] for c in sel["commits"]], ["feat(consumer): send to the DLQ after 5 tries", "feat(dlq): add a dead letter queue"])
        self.assertEqual({f["path"] for f in sel["files"]}, {"src/consumer.ts", "src/dlq.ts"})
        self.assertNotEqual(sel["base"], sel["head"])

    def test_select_explains_why_nothing_matched(self):
        self.explain("start", "alice-dlq", "--request", "x")
        out = self.explain("select", "alice-dlq", "--author", "nobody")
        self.assertEqual(out.returncode, 2)
        self.assertIn("no commits match", out.stderr)
        self.assertEqual(self.explain("select", "alice-dlq", "--author", "x; rm -rf /").returncode, 2)

    def test_map_domain_notes_and_validate(self):
        self.explain("start", "alice-dlq", "--request", "x")
        self.explain("select", "alice-dlq", "--author", "alicen")
        self.assertEqual(self.map("begin-task", "alice-dlq").returncode, 0)
        self.map("node", "consumer", "--label", "Consumer loop", "--kind", "module", "--files", "src/consumer.ts", "--why", "Runs handlers", "--existing")
        self.map("layout")
        self.map("node", "dlq", "--label", "Dead letter queue", "--kind", "module", "--files", "src/dlq.ts", "--why", "Parks failing messages")
        self.map("edge", "consumer", "dlq", "--label", "5 failures")
        self.map("changed", "consumer")
        self.assertFalse(os.path.exists(os.path.join(self.root, ".code-village", "map.json")), "the task map is untouched")
        self.assertEqual({n["id"] for n in self.read("map.json")["nodes"]}, {"consumer", "dlq"})

        self.assertEqual(self.explain("domain", "alice-dlq", "--topic", "NATS JetStream", "--what", "A message system that keeps messages.",
                                      "--link", "Docs|https://docs.nats.io").returncode, 0)
        self.assertEqual(self.explain("domain", "alice-dlq", "--topic", "X", "--what", "y", "--link", "Docs|http://x").returncode, 2)
        ok = self.explain("feature", "alice-dlq", "--id", "max-deliver", "--name", "Max deliveries", "--plain", "Counts deliveries.", "--nodes", "consumer", "--focus")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        bad = self.explain("feature", "alice-dlq", "--id", "acks", "--name", "Acks", "--plain", "x", "--nodes", "ghost")
        self.assertIn("unknown map node(s): ghost", bad.stderr)
        self.assertIn("plain is", self.explain("feature", "alice-dlq", "--id", "long", "--name", "L", "--plain", "x" * 300).stderr)
        self.explain("note", "alice-dlq", "--node", "dlq", "--text", "New: parks messages.", "--features", "max-deliver")

        self.assertIn("explanation.md is missing", self.explain("validate", "alice-dlq").stdout)
        with open(os.path.join(self.dir, "explanation.md"), "w") as f:
            f.write("## In short\nAlice added a DLQ.\n")
        self.assertEqual(self.explain("validate", "alice-dlq").stdout.strip(), "OK")
        domain = self.read("domain.json")
        self.assertEqual(domain["features"][0], {"id": "max-deliver", "name": "Max deliveries", "plain": "Counts deliveries.", "nodes": ["consumer"], "focus": True})
        self.assertIn("alice-dlq: x (2 commits)", self.explain("list").stdout)


if __name__ == "__main__":
    unittest.main()
