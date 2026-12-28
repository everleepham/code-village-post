"""Tests for tools/overview.py: the big picture of a codebase (/village:explain the big picture)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import overview  # noqa: E402

GO_MOD = "github.com/acme/shop-api"
SHOP = {
    "shop-api": {
        "go.mod": f"module {GO_MOD}\n\ngo 1.22\n\nrequire (\n\tgithub.com/nats-io/nats.go v1.31.0\n\tgithub.com/jackc/pgx/v5 v5.5.0\n\tgithub.com/go-chi/chi/v5 v5.0.10\n)\n",
        "docker-compose.yml": "services:\n  nats:\n    image: nats:2.10\n  db:\n    image: postgres:16\n",
        "cmd/api/main.go": f'package main\n\nimport (\n\t"net/http"\n\t"{GO_MOD}/internal/checkout"\n\t"{GO_MOD}/internal/store"\n)\n\nfunc main() {{\n\tcheckout.Mount(store.Open())\n\thttp.ListenAndServe(":8080", nil)\n}}\n',
        "internal/checkout/handler.go": f'package checkout\n\nimport (\n\t"github.com/go-chi/chi/v5"\n\t"{GO_MOD}/internal/events"\n\t"{GO_MOD}/internal/store"\n)\n\nfunc Mount(db *store.DB) {{\n\tr := chi.NewRouter()\n\tr.Post("/checkout", nil)\n\tr.Get("/cart", nil)\n\t_ = events.Publish\n}}\n',
        "internal/events/bus.go": 'package events\n\nimport "github.com/nats-io/nats.go"\n\nfunc Publish(nc *nats.Conn) {}\n',
        "internal/store/db.go": 'package store\n\nimport "github.com/jackc/pgx/v5"\n\ntype DB struct{ c *pgx.Conn }\n\nfunc Open() *DB { return &DB{} }\n',
        "internal/store/db_test.go": "package store\n",
        "vendor/x/y.go": "package y\n",
    },
    "inventory-worker": {
        "requirements.txt": "nats-py==2.6\npsycopg[binary]==3.1\n# a comment\n",
        "app/__init__.py": "",
        "app/main.py": "import asyncio\nfrom app.consumer import listen\n\nif __name__ == '__main__':\n    asyncio.run(listen())\n",
        "app/consumer.py": "import nats\nfrom .stock import reserve\n\nasync def listen():\n    pass\n",
        "app/stock.py": "import psycopg\n\ndef reserve(data):\n    pass\n",
        "tests/test_stock.py": "def test_reserve(): pass\n",
    },
    "web": {
        "package.json": json.dumps({"name": "web", "dependencies": {"react": "18", "next": "14", "stripe": "14"}}),
        "src/pages/checkout.tsx": "import { Cart } from '@/components/Cart'\nimport { pay } from '../lib/pay'\nexport default function C(){ return null }\n",
        "src/components/Cart.tsx": "import { pay } from '../lib/pay'\nexport function Cart(){ return null }\n",
        "src/lib/pay.ts": "import Stripe from 'stripe'\nexport function pay(){}\n",
        "node_modules/react/index.js": "module.exports = {}\n",
    },
}


def make_shop(root, repos=SHOP):
    for repo, files in repos.items():
        for rel, text in files.items():
            path = os.path.join(root, repo, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(text)
        subprocess.run(["git", "init", "-q", os.path.join(root, repo)], check=True)
    os.makedirs(os.path.join(root, ".code-village"), exist_ok=True)
    with open(os.path.join(root, ".code-village", "project.json"), "w") as f:
        json.dump({"project": "acme", "repos": [{"name": r, "path": r, "access": "read"} for r in repos]}, f)


class Base(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="cvp-overview-")
        self.addCleanup(shutil.rmtree, self.root, True)
        make_shop(self.root)

    def tool(self, name, *args):
        return subprocess.run([sys.executable, os.path.join(ROOT, "tools", name), "--dir", self.root, *args], capture_output=True, text=True)

    def ok(self, name, *args):
        out = self.tool(name, *args)
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        return out.stdout

    def record(self, name):
        with open(os.path.join(self.root, ".code-village", "explain", "overview", name)) as f:
            return json.load(f)

    def repo(self, name):
        return next(r for r in self.record("overview.json")["repos"] if r["name"] == name)


class ScanTests(Base):
    def setUp(self):
        super().setUp()
        self.ok("explain.py", "start", "overview", "--request", "the big picture")
        self.ok("explain.py", "select", "overview", "--overview")
        self.summary = self.ok("overview.py", "scan", "overview")

    def test_parts_imports_and_entry_points_per_repo(self):
        api = self.repo("shop-api")
        keys = [m["key"] for m in api["modules"]]
        self.assertTrue({"cmd/api", "internal/checkout", "internal/events", "internal/store", "(tests)"} <= set(keys), keys)
        self.assertFalse(any("vendor" in k for k in keys), "vendored code is not a part")
        self.assertEqual(api["languages"], {"Go": 5})
        edges = {(e["from"], e["to"]) for e in api["edges"]}
        self.assertEqual(edges, {("cmd/api", "internal/checkout"), ("cmd/api", "internal/store"),
                                 ("internal/checkout", "internal/events"), ("internal/checkout", "internal/store")})
        self.assertEqual([e["path"] for e in api["entries"]], ["cmd/api/main.go"])
        self.assertEqual(next(m for m in api["modules"] if m["key"] == "internal/checkout")["routes"], 2)
        tech = {t["name"]: t for t in api["tech"]}
        self.assertEqual(tech["NATS"]["modules"], ["internal/events"])
        self.assertEqual(tech["PostgreSQL"]["modules"], ["internal/store"])
        self.assertTrue(tech["NATS"].get("runs_locally"), "docker-compose runs it")
        self.assertIn("shop-api/go.mod:", tech["NATS"]["evidence"])

    def test_a_package_holding_all_the_code_is_split_into_its_files(self):
        worker = self.repo("inventory-worker")
        keys = {m["key"] for m in worker["modules"]}
        self.assertTrue({"app/main", "app/consumer", "app/stock"} <= keys, keys)
        self.assertEqual({(e["from"], e["to"]) for e in worker["edges"]}, {("app/main", "app/consumer"), ("app/consumer", "app/stock")})
        self.assertEqual([e["path"] for e in worker["entries"]], ["app/main.py"])
        self.assertEqual({t["name"]: t["modules"] for t in worker["tech"]}, {"NATS": ["app/consumer"], "PostgreSQL": ["app/stock"]})

    def test_typescript_relative_and_alias_imports(self):
        web = self.repo("web")
        self.assertEqual({(e["from"], e["to"]) for e in web["edges"]},
                         {("src/pages", "src/components"), ("src/pages", "src/lib"), ("src/components", "src/lib")})
        self.assertEqual(web["files"], 3, "node_modules is skipped")
        self.assertEqual({t["name"] for t in web["tech"]}, {"Stripe", "Next.js", "React"})

    def test_the_summary_is_short_and_names_what_matters(self):
        self.assertIn("shop-api: 5 code files (Go 5)", self.summary)
        self.assertIn("starts: cmd/api/main.go", self.summary)
        self.assertIn("uses: NATS (internal/events)", self.summary)
        self.assertIn("tests: 1 files", self.summary)


class DraftTests(Base):
    def setUp(self):
        super().setUp()
        self.ok("explain.py", "start", "overview", "--request", "the big picture")
        self.ok("explain.py", "select", "overview", "--overview")
        self.ok("overview.py", "scan", "overview")
        self.out = self.ok("overview.py", "draft", "overview")
        self.map = self.record("map.json")
        self.by = {n["id"]: n for n in self.map["nodes"]}

    def test_one_lane_per_repo_and_one_for_what_is_outside_the_code(self):
        self.assertEqual([l["label"] for l in self.map["lanes"]], ["shop-api", "inventory-worker", "outside the code", "web"])
        self.assertEqual(self.by["x-nats"]["kind"], "queue")
        self.assertEqual(self.by["x-stripe"]["kind"], "external")
        self.assertNotIn("repo", self.by["x-nats"])
        self.assertFalse(any(n["id"].startswith("x-react") for n in self.map["nodes"]), "a UI library is not a box")

    def test_where_a_program_starts_is_coloured_and_sits_on_the_left(self):
        starts = sorted(n["id"] for n in self.map["nodes"] if n.get("added_by"))
        self.assertEqual(starts, ["r1-cmd-api", "r2-app-main"])
        self.assertEqual(self.by["r1-cmd-api"]["files"][0], "cmd/api/main.go")
        self.assertLess(self.by["r1-cmd-api"]["x"], self.by["r1-internal-checkout"]["x"])
        self.assertLess(self.by["r1-internal-checkout"]["x"], self.by["r1-internal-events"]["x"], "what is used sits right of what uses it")
        self.assertEqual(self.by["r1-internal-checkout"]["kind"], "api", "it has routes")
        self.assertFalse(any("test" in n["id"] for n in self.map["nodes"]))
        self.assertTrue(any(e["from"] == "r1-internal-events" and e["to"] == "x-nats" for e in self.map["edges"]))
        self.assertTrue(all(e["label"] is None for e in self.map["edges"]), "imports carry no label")

    def test_parts_never_overlap(self):
        spots = [(n["x"], n["y"]) for n in self.map["nodes"]]
        self.assertEqual(len(spots), len(set(spots)))
        for lane in self.map["lanes"]:
            inside = [n for n in self.map["nodes"] if (n.get("repo") or "") == lane["repo"]]
            self.assertTrue(all(lane["y"] < n["y"] < lane["y"] + lane["h"] for n in inside), lane)

    def test_trim_layout_and_the_map_tool_agree(self):
        self.ok("overview.py", "trim", "overview", "r3-src-components")
        self.assertNotIn("r3-src-components", {n["id"] for n in self.record("map.json")["nodes"]})
        self.assertFalse(any("r3-src-components" in (e["from"], e["to"]) for e in self.record("map.json")["edges"]))
        self.assertIn("no part", self.tool("overview.py", "trim", "overview", "nope").stderr)
        mp = os.path.join(".code-village", "explain", "overview", "map.json")
        self.ok("map.py", "--map", mp, "node", "r1-cmd-api", "--label", "API server", "--why", "Starts the HTTP API")
        self.ok("overview.py", "layout", "overview")
        self.assertEqual(next(n for n in self.record("map.json")["nodes"] if n["id"] == "r1-cmd-api")["label"], "API server")
        self.assertIn("flowchart LR", self.ok("map.py", "--map", mp, "mermaid"))

    def test_flows_to_explain_next(self):
        out = self.tool("overview.py", "next", "overview", "--flow", "checkout", "--why", "The main user action.", "--start", "bad")
        self.assertIn("repo/path:line", out.stderr)
        self.ok("overview.py", "next", "overview", "--flow", "checkout", "--why", "The main user action.", "--start", "shop-api/internal/checkout/handler.go:9")
        self.ok("overview.py", "next", "overview", "--flow", "Checkout", "--why", "Said again: replaces the first.")
        nxt = self.record("overview.json")["next"]
        self.assertEqual([(n["flow"], n["command"]) for n in nxt], [("Checkout", "/village:explain the Checkout flow")])
        for i in range(5):
            self.ok("overview.py", "next", "overview", "--flow", f"flow {i}", "--why", "x")
        self.assertIn("at most 6", self.tool("overview.py", "next", "overview", "--flow", "one more", "--why", "x").stderr)
        self.ok("overview.py", "scan", "overview")
        self.assertEqual(len(self.record("overview.json")["next"]), 6, "a new scan keeps the flows")


class SelectionTests(Base):
    def test_overview_selection_validation_and_list(self):
        self.ok("explain.py", "start", "overview", "--request", "the big picture")
        self.assertIn("shop-api, inventory-worker, web", self.ok("explain.py", "select", "overview", "--overview"))
        self.assertEqual(self.tool("explain.py", "select", "overview", "--overview", "--author", "bob").returncode, 2)
        sel = self.record("selection.json")
        self.assertEqual((sel["kind"], sel["who"], sel["repos"]), ("overview", "the whole codebase", ["shop-api", "inventory-worker", "web"]))
        problems = self.tool("explain.py", "validate", "overview").stdout
        self.assertIn("overview.json is missing", problems)
        self.ok("overview.py", "scan", "overview")
        self.ok("overview.py", "draft", "overview")
        self.assertIn("say which flows to explain next", self.tool("explain.py", "validate", "overview").stdout)
        self.ok("overview.py", "next", "overview", "--flow", "checkout", "--why", "The main user action.")
        with open(os.path.join(self.root, ".code-village", "explain", "overview", "explanation.md"), "w") as f:
            f.write("## In short\nA shop.\n")
        self.assertEqual(self.ok("explain.py", "validate", "overview").strip(), "OK")
        self.assertIn("overview: the big picture (the big picture)", self.ok("explain.py", "list"))

    def test_a_missing_repo_folder_is_named(self):
        shutil.rmtree(os.path.join(self.root, "web"))
        self.ok("explain.py", "start", "overview", "--request", "x")
        self.assertIn("repo web", self.tool("overview.py", "scan", "overview").stderr)


class UnitTests(unittest.TestCase):
    def test_parts_and_tests(self):
        self.assertEqual(overview.module_of("main.go"), "(root)")
        self.assertEqual(overview.module_of("src/app/api/x.ts"), "src/app/api")
        self.assertEqual(overview.module_of("internal/billing/a/b.go"), "internal/billing")
        self.assertEqual(overview.module_of("billing/a/b.py"), "billing")
        self.assertTrue(overview.is_test("pkg/x/x_test.go") and overview.is_test("src/a.spec.ts") and overview.is_test("tests/a.py"))
        self.assertFalse(overview.is_test("src/contest.ts"))

    def test_technologies(self):
        self.assertEqual(overview.technology("github.com/nats-io/nats.go"), ("NATS", "queue"))
        self.assertEqual(overview.technology("pg"), ("PostgreSQL", "db"))
        self.assertEqual(overview.technology("express"), ("Express", "lib"))
        self.assertIsNone(overview.technology("lodash"))
        self.assertIsNone(overview.technology("expressive"), "names are matched whole where it matters")


if __name__ == "__main__":
    unittest.main()
