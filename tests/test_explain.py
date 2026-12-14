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


FLOW_REPOS = {
    "shop-api": {"src/orders/checkout.ts": "export async function checkout(order) {\n  await publish('inventory.reserve', order.items);\n}\n",
                 "src/events/publisher.ts": "export const publish = (subject, data) => nats.publish(subject, data);\n"},
    "inventory-worker": {"consumer/reserve.go": "package consumer\n\nfunc Reserve(items []Item) { store.Decrement(items); warehouse.Push(items) }\n",
                         "store/stock.go": "package store\n\nfunc Decrement(items []Item) {}\n"},
    "warehouse-sync": {"api/stock_handler.py": "def put_stock(request):\n    push(request.json)\n",
                       "sync/push.py": "def push(items):\n    erp.update(items)\n"},
}


def make_flow_demo(root):
    """Three repos side by side under one project; Alice changed two of them."""
    for name, files in FLOW_REPOS.items():
        repo = os.path.join(root, name)
        git = lambda *a, who=("-c", "user.name=Bob Tran", "-c", "user.email=bob@x"): subprocess.run(["git", "-C", repo, *who, *a], check=True, capture_output=True)
        os.makedirs(repo)
        git("init", "-q", "-b", "main")
        for rel, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(repo, rel)), exist_ok=True)
            with open(os.path.join(repo, rel), "w") as f:
                f.write(text)
        git("add", "-A"); git("commit", "-qm", "feat: first version")
        if name != "warehouse-sync":
            first = next(iter(files))
            with open(os.path.join(repo, first), "a") as f:
                f.write("// retry when the stock is locked\n")
            git("commit", "-qam", f"fix({name}): retry when the stock is locked", who=ALICE)
    os.makedirs(os.path.join(root, ".code-village"))
    with open(os.path.join(root, ".code-village", "project.json"), "w") as f:
        json.dump({"project": "shop", "repos": [{"name": n, "path": n, "access": "read"} for n in FLOW_REPOS]}, f)


def build_flow_explanation(root, slug="sync-inventory"):
    """make_flow_demo, then a finished explanation of the sync inventory flow across its three repos."""
    make_flow_demo(root)
    def run(tool, *a):
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", tool), "--dir", root, *a], check=True, capture_output=True)
    E = lambda *a: run("explain.py", *a)
    M = lambda *a: run("map.py", "--map", f".code-village/explain/{slug}/map.json", *a)
    E("start", slug, "--request", "explain the sync inventory flow")
    E("select", slug, "--flow", "sync inventory")
    for repo, paths in (("shop-api", ["src/orders/checkout.ts", "src/events/publisher.ts"]), ("inventory-worker", ["consumer/reserve.go"]),
                        ("warehouse-sync", ["api/stock_handler.py", "sync/push.py"])):
        E("select", slug, "--flow", "sync inventory", "--add", "--repo", repo, *sum((["--path", p] for p in paths), []))
    M("begin-task", slug)
    for nid, label, kind, repo, files in (("checkout", "Checkout", "api", "shop-api", "src/orders/checkout.ts"),
                                          ("publisher", "Event publisher", "module", "shop-api", "src/events/publisher.ts"),
                                          ("reserve", "Reserve consumer", "module", "inventory-worker", "consumer/reserve.go"),
                                          ("stock-api", "Stock endpoint", "api", "warehouse-sync", "api/stock_handler.py"),
                                          ("push", "ERP push", "module", "warehouse-sync", "sync/push.py")):
        M("node", nid, "--label", label, "--kind", kind, "--repo", repo, "--files", files, "--why", "On the flow")
    M("node", "stock-db", "--label", "Stock table", "--kind", "db", "--repo", "inventory-worker", "--files", "store/stock.go", "--why", "Keeps stock counts", "--existing")
    M("node", "nats", "--label", "NATS", "--kind", "queue", "--why", "Carries the events", "--existing")
    for a, b, label, step in (("checkout", "publisher", "reserve", 1), ("publisher", "nats", "publishes", 2), ("nats", "reserve", "delivers", 3),
                              ("reserve", "stock-api", "PUT /stock", 4), ("stock-api", "push", "queues", 5)):
        M("edge", a, b, "--label", label, "--step", str(step))
    M("edge", "reserve", "stock-db", "--label", "decrements", "--existing")
    M("layout", "--lanes")
    E("domain", slug, "--topic", "Inventory sync", "--what", "Keeping the stock count the same in every service.")
    E("feature", slug, "--id", "events", "--name", "Events", "--plain", "A service announces what happened.", "--nodes", "publisher,nats,reserve", "--focus")
    E("note", slug, "--node", "reserve", "--text", "Takes the items out of stock, then tells the warehouse.")
    with open(os.path.join(root, ".code-village", "explain", slug, "explanation.md"), "w") as f:
        f.write("## In short\nAn order changes the stock count in three repos.\n")
    E("finish", slug)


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

    def test_start_and_finish_lock_and_free_the_session(self):
        lock = os.path.join(self.root, ".code-village", "explain", "locks", "3f1c2a9e-0b7d-4c55.json")
        self.assertEqual(self.explain("start", "alice-dlq", "--request", "explain what @alicen added", "--session", "3f1c2a9e-0b7d-4c55").returncode, 0)
        with open(lock) as f:
            self.assertEqual(json.load(f)["slug"], "alice-dlq")
        self.explain("finish", "alice-dlq")
        self.assertFalse(os.path.exists(lock))

    def test_lock_and_latest_add_to_an_explanation_that_exists(self):
        self.explain("start", "first", "--request", "explain src")
        self.explain("start", "second", "--request", "explain the dlq")
        self.assertEqual(self.explain("latest").stdout.strip(), "second")
        self.explain("finish", "second")
        out = self.explain("lock", "first", "--session", "3f1c2a9e-0b7d-4c55")
        self.assertIn("read-only for this session", out.stdout)
        with open(os.path.join(self.root, ".code-village", "explain", "first", "selection.json")) as f:
            self.assertEqual(json.load(f)["request"], "explain src", "lock keeps the request")
        self.assertIn("no explanation 'nope'", self.explain("lock", "nope").stderr)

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


class SeveralReposTests(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix=".cvp-flow-", dir=os.path.expanduser("~")))
        self.addCleanup(shutil.rmtree, self.root, True)
        make_flow_demo(self.root)

    def run_tool(self, tool, *args):
        return subprocess.run([sys.executable, os.path.join(ROOT, "tools", tool), "--dir", self.root, *args], capture_output=True, text=True)

    def selection(self, slug):
        with open(os.path.join(self.root, ".code-village", "explain", slug, "selection.json")) as f:
            return json.load(f)

    def test_a_person_across_every_repo(self):
        self.run_tool("explain.py", "start", "alice", "--request", "what did @alicen change")
        out = self.run_tool("explain.py", "select", "alice", "--author", "alicen", "--all-repos")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("shop-api: 1 commit(s) by Alice Nguyen", out.stdout)
        self.assertIn("inventory-worker: 1 commit(s)", out.stdout)
        self.assertNotIn("warehouse-sync", out.stdout)
        sel = self.selection("alice")
        self.assertEqual(sel["repos"], ["shop-api", "inventory-worker"])
        self.assertEqual({c["repo"] for c in sel["commits"]}, {"shop-api", "inventory-worker"})
        self.assertEqual(sel["who"], "Alice Nguyen")
        self.assertIn("try --all-repos", self.run_tool("explain.py", "select", "alice", "--author", "alicen", "--repo", "warehouse-sync").stderr)
        self.assertIn("not in .code-village/project.json", self.run_tool("explain.py", "select", "alice", "--repo", "nope").stderr)

    def test_a_flow_across_three_repos(self):
        E = lambda *a: self.run_tool("explain.py", *a)
        E("start", "sync-inventory", "--request", "explain the sync inventory flow")
        self.assertIn("no paths yet", E("select", "sync-inventory", "--flow", "sync inventory").stdout)
        for repo, paths in (("shop-api", ["src/orders/checkout.ts", "src/events"]), ("inventory-worker", ["consumer/reserve.go"]),
                            ("warehouse-sync", ["api/stock_handler.py", "sync/push.py"])):
            out = E("select", "sync-inventory", "--flow", "sync inventory", "--add", "--repo", repo, *sum((["--path", p] for p in paths), []))
            self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("not found in shop-api: src/nope.ts", E("select", "sync-inventory", "--flow", "sync inventory", "--add", "--repo", "shop-api", "--path", "src/nope.ts").stderr)
        sel = self.selection("sync-inventory")
        self.assertEqual((sel["kind"], sel["flow"], sel["repos"]), ("flow", "sync inventory", ["shop-api", "inventory-worker", "warehouse-sync"]))
        self.assertEqual(sel["commits"], [])

        M = lambda *a: self.run_tool("map.py", "--map", ".code-village/explain/sync-inventory/map.json", *a)
        M("begin-task", "sync-inventory")
        for nid, label, repo, files in (("checkout", "Checkout", "shop-api", "src/orders/checkout.ts"), ("publisher", "Event publisher", "shop-api", "src/events/publisher.ts"),
                                        ("reserve", "Reserve consumer", "inventory-worker", "consumer/reserve.go"),
                                        ("stock-api", "Stock endpoint", "warehouse-sync", "api/stock_handler.py"), ("push", "ERP push", "warehouse-sync", "sync/push.py")):
            self.assertEqual(M("node", nid, "--label", label, "--kind", "module", "--repo", repo, "--files", files, "--why", "On the flow").returncode, 0)
        M("node", "stock-db", "--label", "Stock table", "--kind", "db", "--repo", "inventory-worker", "--files", "store/stock.go", "--why", "Keeps stock counts", "--existing")
        M("node", "nats", "--label", "NATS", "--kind", "queue", "--why", "Carries the events", "--existing")
        for a, b, label, step in (("checkout", "publisher", "reserve stock", 1), ("publisher", "nats", "publishes", 2), ("nats", "reserve", "delivers", 3),
                                  ("reserve", "stock-api", "PUT /stock", 4), ("stock-api", "push", "pushes", 5)):
            self.assertEqual(M("edge", a, b, "--label", label, "--step", str(step)).returncode, 0)
        M("edge", "reserve", "stock-db", "--label", "decrements", "--existing")
        self.assertIn("must be a number", M("edge", "push", "nats", "--step", "99").stderr)
        out = M("layout", "--lanes")
        self.assertIn("in 4 lane(s)", out.stdout)
        with open(os.path.join(self.root, ".code-village", "explain", "sync-inventory", "map.json")) as f:
            m = json.load(f)
        # lanes in the order the flow reaches them: NATS sits between the shop and the worker
        self.assertEqual([l["label"] for l in m["lanes"]], ["shop-api", "outside the repos", "inventory-worker", "warehouse-sync"])
        pos = {n["id"]: (n["x"], n["y"]) for n in m["nodes"]}
        lane_of = lambda nid: next(i for i, l in enumerate(m["lanes"]) if l["y"] <= pos[nid][1] <= l["y"] + l["h"])
        self.assertEqual([lane_of(n) for n in ("checkout", "publisher", "reserve", "stock-db", "stock-api", "push", "nats")], [0, 0, 2, 2, 3, 3, 1])
        # the flow reads left to right: every step ends at or right of where it starts
        for e in m["edges"]:
            if e.get("step"):
                self.assertLessEqual(pos[e["from"]][0], pos[e["to"]][0], e)
        self.assertEqual(len(set(pos.values())), len(pos), "no two parts share a spot")
        # no part sits on a straight drop between two lanes
        for e in m["edges"]:
            if e.get("step") and pos[e["from"]][0] == pos[e["to"]][0]:
                y1, y2 = sorted((pos[e["from"]][1], pos[e["to"]][1]))
                self.assertFalse([n for n, (x, y) in pos.items() if x == pos[e["from"]][0] and y1 < y < y2], e)
        mermaid = M("mermaid").stdout
        self.assertIn('subgraph inventory_worker["inventory-worker"]', mermaid)
        self.assertIn('reserve -->|"4 · PUT /stock"| stock_api', mermaid)

        E("domain", "sync-inventory", "--topic", "Inventory sync", "--what", "Keeping stock counts the same in the shop, the worker and the warehouse.")
        with open(os.path.join(self.root, ".code-village", "explain", "sync-inventory", "explanation.md"), "w") as f:
            f.write("## In short\nAn order reserves stock in three places.\n")
        self.assertEqual(E("validate", "sync-inventory").stdout.strip(), "OK")
        M("node", "orphan", "--label", "Orphan", "--kind", "module", "--files", "x.go", "--why", "No repo")
        self.assertIn("node orphan: has files but --repo is missing", E("validate", "sync-inventory").stdout)


if __name__ == "__main__":
    unittest.main()
