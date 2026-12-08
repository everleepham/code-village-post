"""Tests for tools/learning.py: rules saved from the human's own ideas, for quizzes later."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import learning  # noqa: E402


class LearningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix=".cvp-learn-", dir=os.path.expanduser("~"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.rec = os.path.join(self.tmp, ".code-village")
        os.makedirs(self.rec)
        with open(os.path.join(self.rec, "state.json"), "w") as f:
            json.dump({"task": "idempotent-refunds"}, f)

    def run_cli(self, *args):
        return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "learning.py"), "--dir", self.tmp, *args],
                              capture_output=True, text=True)

    def test_add_list_and_task_from_state(self):
        out = self.run_cli("add", "--concept", "check before act", "--rule", "Check the key before any money moves",
                           "--why", "A check after the refund cannot undo the refund.",
                           "--idea", "check the key after calling the gateway")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("added: K1", out.stdout)
        entries = learning.load(self.rec)
        self.assertEqual(entries[0]["task"], "idempotent-refunds")
        self.assertEqual(entries[0]["source"], "idea-review")
        self.assertIn("K1 [check before act]", self.run_cli("list").stdout)

    def test_the_same_rule_is_counted_not_duplicated(self):
        learning.add(self.rec, "atomic writes", "Use one atomic operation for check-and-set", "Two requests can pass the check together.")
        entry, new = learning.add(self.rec, "Atomic writes", "use one atomic operation for check and set!", "Again.")
        self.assertFalse(new)
        self.assertEqual(entry["seen"], 2)
        self.assertEqual(len(learning.load(self.rec)), 1)

    def test_long_or_missing_text_is_refused_with_a_reason(self):
        out = self.run_cli("add", "--concept", "a very long concept name", "--rule", "x" * 130, "--why", "")
        self.assertEqual(out.returncode, 2)
        self.assertIn("concept: at most 3 words", out.stderr)
        self.assertIn("rule is 130 characters", out.stderr)
        self.assertIn("why is required", out.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.rec, "learning.jsonl")))

    def test_validate_reports_bad_lines(self):
        learning.add(self.rec, "retries", "Retry only requests that are safe to repeat", "A repeated payment pays twice.")
        self.assertEqual(self.run_cli("validate").stdout.strip(), "OK")
        with open(os.path.join(self.rec, "learning.jsonl"), "a") as f:
            f.write(json.dumps({"id": "K2", "concept": "", "rule": "r", "why": "w", "source": "idea-review"}) + "\n")
        out = self.run_cli("validate")
        self.assertEqual(out.returncode, 1)
        self.assertIn("K2: concept is required", out.stdout)


if __name__ == "__main__":
    unittest.main()
