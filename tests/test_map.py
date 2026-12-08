"""Tests for tools/map.py: short labels, task colours, stable placement, mermaid."""

import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import map as cmap  # noqa: E402


class MapTool(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="cvp-map-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        os.makedirs(os.path.join(self.dir, ".code-village"))

    def run_map(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cmap.main(["--dir", self.dir, *args])
        return code, out.getvalue().strip(), err.getvalue().strip()

    def ok(self, *args):
        code, out, err = self.run_map(*args)
        self.assertEqual(code, 0, err)
        return out

    def data(self):
        with open(os.path.join(self.dir, ".code-village", "map.json")) as f:
            return json.load(f)

    def base_map(self):
        self.ok("begin-task", "refund-emails")
        for nid, label, kind in [("router", "HTTP router", "api"), ("handler", "Refund handler", "module"),
                                 ("service", "Refund service", "module"), ("pg", "Postgres", "db")]:
            self.ok("node", nid, "--label", label, "--kind", kind, "--existing")
        for a, b in [("router", "handler"), ("handler", "service"), ("service", "pg")]:
            self.ok("edge", a, b, "--existing")
        self.ok("layout")

    def test_labels_must_stay_short(self):
        self.ok("begin-task", "t1")
        code, _, err = self.run_map("node", "x", "--label", "The refund request handler module", "--kind", "module")
        self.assertEqual(code, 2)
        self.assertIn("too long", err)
        code, _, err = self.run_map("node", "x", "--label", "Ok", "--kind", "widget")
        self.assertIn("kind must be one of", err)
        self.ok("node", "a", "--label", "A", "--kind", "module")
        self.ok("node", "b", "--label", "B", "--kind", "module")
        code, _, err = self.run_map("edge", "a", "b", "--label", "sends the money to")
        self.assertIn("too long", err)

    def test_first_layout_places_every_node_without_overlap(self):
        self.base_map()
        nodes = self.data()["nodes"]
        self.assertTrue(all("x" in n for n in nodes))
        for i, a in enumerate(nodes):
            for b in nodes[i + 1:]:
                self.assertTrue(abs(a["x"] - b["x"]) >= cmap.NODE_W or abs(a["y"] - b["y"]) >= cmap.NODE_H, (a["id"], b["id"]))

    def test_new_task_grows_the_map_without_moving_old_nodes(self):
        self.base_map()
        before = {n["id"]: (n["x"], n["y"]) for n in self.data()["nodes"]}
        self.ok("begin-task", "idempotent-refunds")
        self.ok("node", "idem", "--label", "Idempotency check", "--kind", "module", "--planned")
        self.ok("edge", "handler", "idem", "--label", "checks", "--planned")
        self.ok("node", "redis", "--label", "Redis", "--kind", "db", "--planned")
        self.ok("edge", "idem", "redis", "--planned")
        self.ok("changed", "handler")
        self.ok("built", "idem")
        d = self.data()
        after = {n["id"]: (n["x"], n["y"]) for n in d["nodes"]}
        for nid, xy in before.items():
            self.assertEqual(after[nid], xy, f"{nid} moved")
        idem = next(n for n in d["nodes"] if n["id"] == "idem")
        handler = next(n for n in d["nodes"] if n["id"] == "handler")
        self.assertEqual((idem["added_by"], idem["planned"]), ("idempotent-refunds", False))
        self.assertLess(abs(idem["x"] - handler["x"]) + abs(idem["y"] - handler["y"]), 500)  # placed next to its neighbour
        self.assertEqual(handler["changed_by"], ["idempotent-refunds"])
        edge = next(e for e in d["edges"] if e["to"] == "idem")
        self.assertFalse(edge["planned"])
        self.assertIn("+1 new, 1 changed, 1 planned", self.ok("summary"))

    def test_isolated_nodes_wait_for_layout(self):
        self.base_map()
        self.ok("begin-task", "t2")
        self.ok("node", "lonely", "--label", "Lonely job", "--kind", "module")
        self.assertNotIn("x", next(n for n in self.data()["nodes"] if n["id"] == "lonely"))
        self.ok("layout")
        self.assertIn("x", next(n for n in self.data()["nodes"] if n["id"] == "lonely"))

    def test_only_planned_nodes_of_the_current_task_can_be_dropped(self):
        self.base_map()
        self.ok("begin-task", "t2")
        code, _, err = self.run_map("drop", "pg")
        self.assertEqual(code, 2)
        self.ok("node", "job", "--label", "Key cleanup", "--kind", "module", "--planned")
        self.ok("edge", "job", "pg", "--planned")
        self.ok("drop", "job")
        self.assertFalse(any(e["from"] == "job" for e in self.data()["edges"]))

    def test_mermaid_marks_tasks(self):
        self.base_map()
        self.ok("begin-task", "t2")
        self.ok("node", "redis", "--label", "Redis", "--kind", "db")
        self.ok("edge", "service", "redis", "--label", "caches")
        out = self.ok("mermaid", "--task-only")
        self.assertTrue(out.startswith("flowchart LR"))
        self.assertIn('redis[("Redis")]:::now', out)
        self.assertIn("service -->|caches| redis", out)
        self.assertNotIn("router", out)  # not in the task's neighbourhood

    def test_missing_task_or_node_is_explained(self):
        code, _, err = self.run_map("node", "a", "--label", "A", "--kind", "module")
        self.assertIn("begin-task", err)
        self.ok("begin-task", "t1")
        code, _, err = self.run_map("edge", "a", "b")
        self.assertIn("add it first", err)


if __name__ == "__main__":
    unittest.main()
