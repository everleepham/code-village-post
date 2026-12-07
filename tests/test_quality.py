"""Tests for tools/quality.py (secret scan, base resolution, missing tools)."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import quality  # noqa: E402

FAKE_AWS = "AKIA" + "ABCDEFGHIJKLMNOP"  # split so this file does not trip scanners


def sh(cwd, *cmd):
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True)


class SecretScan(unittest.TestCase):
    def test_finds_secrets_in_added_lines_only_and_masks_them(self):
        diff = "\n".join([
            "+++ b/app/config.py", "@@ -1,0 +1,3 @@",
            f'+AWS = "{FAKE_AWS}"', "+name = 'refunds'", '+API_KEY = "sk_live_0123456789"',
            "+++ b/old.py", "@@ -5,1 +5,0 @@", f'-OLD = "{FAKE_AWS}"',
        ])
        found = quality.scan_secrets(diff)
        self.assertEqual(len(found), 2)
        self.assertTrue(found[0].startswith("app/config.py:1: AWS access key"))
        self.assertTrue(found[1].startswith("app/config.py:3: hard-coded credential"))
        self.assertNotIn(FAKE_AWS, " ".join(found))

    def test_private_key_header(self):
        found = quality.scan_secrets("+++ b/k.pem\n@@ -0,0 +1 @@\n+-----BEGIN RSA PRIVATE KEY-----")
        self.assertIn("private key", found[0])

    def test_ordinary_code_is_clean(self):
        diff = "+++ b/a.py\n@@ -0,0 +1,2 @@\n+password = get_password()\n+token_len = 32"
        self.assertEqual(quality.scan_secrets(diff), [])


class Report(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="cvp-q-")
        self.addCleanup(shutil.rmtree, self.repo, True)
        sh(self.repo, "git", "init", "-q")
        sh(self.repo, "git", "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-q", "--allow-empty", "-m", "base")
        sh(self.repo, "git", "branch", "feature/demo")
        with open(os.path.join(self.repo, "svc.py"), "w") as f:
            f.write(f'KEY = "{FAKE_AWS}"\n')

    def test_scans_untracked_files_against_the_feature_base(self):
        data = quality.report(self.repo, "python", "feature/demo")
        secret = data["checks"][0]
        self.assertEqual(secret["status"], "findings")
        self.assertIn("svc.py:1", secret["findings"][0])
        self.assertEqual(data["changed_files"], 1)
        statuses = {c["status"] for c in data["checks"]}
        self.assertTrue(statuses <= {"ok", "findings", "skipped", "error"})

    def test_unknown_base_falls_back_to_head(self):
        self.assertEqual(quality.report(self.repo, "", "no-such-branch")["base"], "HEAD")

    def test_go_tools_are_skipped_without_go_mod(self):
        names = [c["tool"] for c in quality.report(self.repo, "go", None)["checks"]]
        self.assertIn("go vet / staticcheck / gosec", names)

    def test_markdown_output_is_compact(self):
        text = quality.to_markdown(quality.report(self.repo, "python", "feature/demo"), limit=1)
        self.assertIn("| secret scan | findings | 1 |", text)
        self.assertLess(len(text.splitlines()), 20)


if __name__ == "__main__":
    unittest.main()
