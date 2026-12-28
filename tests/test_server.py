"""Tests for the hub (dashboard API + gates) and the MCP server."""

import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class HubTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.mkdtemp(prefix="cvp-home-")
        cls.port = free_port()
        os.environ["VILLAGE_HOME"] = cls.home
        os.environ["VILLAGE_PORT"] = str(cls.port)
        import common
        import hub
        cls.common, cls.hubmod = common, hub
        cls.token = common.load_or_create_token()
        cls.server = hub.serve(cls.port, cls.home, cls.token)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.project = tempfile.mkdtemp(prefix="cvp-proj-")
        os.makedirs(os.path.join(cls.project, ".code-village"))
        cls.write(cls.project, "project.json", {"project": "demo", "repos": [{"name": "demo", "path": ".", "access": "read"}],
                                                "language": {"explain": "Tiếng Việt"}})

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        shutil.rmtree(cls.home, True)
        shutil.rmtree(cls.project, True)

    @staticmethod
    def write(root, name, data):
        with open(os.path.join(root, ".code-village", name), "w", encoding="utf-8") as f:
            json.dump(data, f)

    def raw(self, method, path, body=None, token=True, host=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Content-Type": "application/json", "Host": host or f"127.0.0.1:{self.port}"}
        if token:
            headers["X-Village-Token"] = self.token
        conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, (json.loads(data) if data and resp.getheader("Content-Type", "").startswith("application/json") else data)


class HubTests(HubTestCase):
    def test_token_and_host_are_required(self):
        self.assertEqual(self.raw("GET", "/api/projects", token=False)[0], 401)
        self.assertEqual(self.raw("GET", "/api/projects", host="evil.example:80")[0], 403)
        self.assertEqual(self.raw("GET", "/api/health")[0], 200)

    def test_dashboard_page_is_served(self):
        status, body = self.raw("GET", "/", token=False)
        self.assertEqual(status, 200)
        self.assertIn(b"It takes a village to understand a codebase", body)
        for gone in ("/paper.html", "/globe.js", "/vendor/three.min.js"):
            self.assertEqual(self.raw("GET", gone, token=False)[0], 404, gone)

    def test_register_rejects_non_projects(self):
        self.assertEqual(self.raw("POST", "/api/projects/register", {"root": self.home})[0], 400)

    def test_project_list_and_detail(self):
        status, reg = self.raw("POST", "/api/projects/register", {"root": self.project})
        self.assertEqual(status, 200)
        status, detail = self.raw("GET", f"/api/projects/{reg['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(detail["explain_language"], "Tiếng Việt")
        self.assertEqual(detail["summary"]["repos"], ["demo"])
        self.assertEqual((detail["summary"]["explanations"], detail["summary"]["latest"]), (0, None))
        projects = self.raw("GET", "/api/projects")[1]["projects"]
        self.assertTrue(any(p["id"] == reg["id"] for p in projects))

    def test_nothing_of_the_code_writing_workflow_is_left(self):
        pid = self.raw("POST", "/api/projects/register", {"root": self.project})[1]["id"]
        self.assertEqual(self.raw("GET", f"/api/projects/{pid}/records/plan.md")[0], 404)
        self.assertEqual(self.raw("POST", "/api/gates", {"project_root": self.project})[0], 404)
        self.assertEqual(self.raw("GET", "/api/health")[1]["busy"], False)


class CodeEndpointTests(HubTestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="cvp-code-")
        self.addCleanup(shutil.rmtree, self.repo, True)
        git = lambda *a: subprocess.run(["git", "-C", self.repo, "-c", "user.email=a@b", "-c", "user.name=a", *a], check=True, capture_output=True)
        git("init", "-q", "-b", "main")
        os.makedirs(os.path.join(self.repo, "internal"))
        with open(os.path.join(self.repo, "internal", "handler.go"), "w") as f:
            f.write("package refund\n\nfunc Create() {}\n")
        git("add", "-A"); git("commit", "-qm", "base"); git("switch", "-qc", "feature/demo")
        with open(os.path.join(self.repo, "internal", "handler.go"), "a") as f:
            f.write("\nfunc check() {}\n")
        with open(os.path.join(self.repo, "internal", "idem.go"), "w") as f:
            f.write("package refund\n")
        with open(os.path.join(self.repo, ".env"), "w") as f:
            f.write("TOKEN=x\n")
        os.makedirs(os.path.join(self.repo, ".code-village"))
        self.write(self.repo, "project.json", {"project": "code", "repos": [{"name": "svc", "path": ".", "access": "read"}]})
        self.write(self.repo, "map.json", {"version": 1, "tasks": [{"id": "t1"}], "current_task": "t1", "nodes": [], "edges": []})
        self.pid = self.raw("POST", "/api/projects/register", {"root": self.repo})[1]["id"]

    def code(self, query):
        return self.raw("GET", f"/api/projects/{self.pid}/code?{query}")

    def test_a_map_from_earlier_versions_is_still_served(self):
        self.assertEqual(self.raw("GET", f"/api/projects/{self.pid}/map")[1]["current_task"], "t1")

    def test_file_and_diff(self):
        status, body = self.code("repo=svc&path=internal/handler.go&mode=file")
        self.assertEqual(status, 200)
        self.assertIn("func check()", body["text"])
        status, body = self.code("repo=svc&path=internal/handler.go&mode=diff")
        self.assertEqual(status, 400, "a diff belongs to an explanation")

    def test_unsafe_requests_are_refused(self):
        self.assertEqual(self.code("repo=svc&path=../../etc/passwd")[0], 400)
        self.assertEqual(self.code("repo=svc&path=/etc/passwd")[0], 400)
        self.assertEqual(self.code("repo=svc&path=.git/config")[0], 400)
        self.assertEqual(self.code("repo=svc&path=.env")[0], 403)
        self.assertEqual(self.code("repo=other&path=internal/handler.go")[0], 404)
        self.assertEqual(self.code("repo=svc&path=internal/missing.go")[0], 404)


class ExplainEndpointTests(HubTestCase):
    def setUp(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from test_explain import make_demo
        self.repo = os.path.realpath(tempfile.mkdtemp(prefix=".cvp-ex-", dir=os.path.expanduser("~")))
        self.addCleanup(shutil.rmtree, self.repo, True)
        make_demo(self.repo)
        tool = lambda *a: subprocess.run([sys.executable, os.path.join(ROOT, "tools", "explain.py"), "--dir", self.repo, *a], check=True, capture_output=True)
        tool("start", "alice-dlq", "--request", "explain what @alicen added")
        tool("select", "alice-dlq", "--author", "alicen")
        with open(os.path.join(self.repo, ".code-village", "explain", "alice-dlq", "explanation.md"), "w") as f:
            f.write("## In short\nAlice added a DLQ.\n")
        # a working-tree change after the explained commits must not show up in their diff
        with open(os.path.join(self.repo, "src", "consumer.ts"), "a") as f:
            f.write("// local edit\n")
        self.pid = self.raw("POST", "/api/projects/register", {"root": self.repo})[1]["id"]

    def test_list_and_payload(self):
        status, body = self.raw("GET", f"/api/projects/{self.pid}/explains")
        self.assertEqual(status, 200)
        self.assertEqual(body["explains"][0]["slug"], "alice-dlq")
        self.assertEqual((body["explains"][0]["commits"], body["explains"][0]["files"], body["explains"][0]["active"]), (2, 2, True))
        status, body = self.raw("GET", f"/api/projects/{self.pid}/explains/alice-dlq")
        self.assertEqual(status, 200)
        self.assertEqual(body["selection"]["who"], "Alice Nguyen")
        self.assertIn("Alice added a DLQ", body["explanation"])
        self.assertEqual(body["map"]["nodes"], [])
        self.assertEqual(self.raw("GET", f"/api/projects/{self.pid}/explains/nobody")[0], 404)
        self.assertEqual(self.raw("GET", f"/api/projects/{self.pid}/explains/..%2Fx")[0], 404)

    def test_the_big_picture_rides_along_with_its_flows_to_explain_next(self):
        self.assertIsNone(self.raw("GET", f"/api/projects/{self.pid}/explains/alice-dlq")[1]["overview"])
        run = lambda name, *a: subprocess.run([sys.executable, os.path.join(ROOT, "tools", name), "--dir", self.repo, *a], check=True, capture_output=True)
        run("explain.py", "start", "overview", "--request", "the big picture")
        run("explain.py", "select", "overview", "--overview")
        run("overview.py", "scan", "overview")
        run("overview.py", "next", "overview", "--flow", "dead letter", "--why", "Where failed messages go.")
        status, body = self.raw("GET", f"/api/projects/{self.pid}/explains/overview")
        self.assertEqual(status, 200)
        self.assertEqual(body["selection"]["kind"], "overview")
        self.assertEqual(body["overview"]["repos"][0]["name"], "jetstream-lib")
        self.assertEqual(body["overview"]["repos"][0]["languages"], {"TypeScript": 2})
        self.assertEqual(body["overview"]["next"][0]["command"], "/village:explain the dead letter flow")
        kinds = {e["slug"]: e["kind"] for e in self.raw("GET", f"/api/projects/{self.pid}/explains")[1]["explains"]}
        self.assertEqual(kinds["overview"], "overview")

    def test_the_anatomy_rides_along_with_both_maps(self):
        tool = lambda *a: subprocess.run([sys.executable, os.path.join(ROOT, "tools", "anatomy.py"), "--dir", self.repo, *a], check=True, capture_output=True)
        tool("--anatomy", ".code-village/explain/alice-dlq/anatomy.json", "add", "src/dlq.ts:toDlq", "src/consumer.ts:consume", "--node", "dlq")
        tool("--anatomy", ".code-village/explain/alice-dlq/anatomy.json", "auto")
        body = self.raw("GET", f"/api/projects/{self.pid}/explains/alice-dlq")[1]
        syms = {s["name"]: s for s in body["map"]["anatomy"]["symbols"]}
        self.assertEqual(set(syms), {"toDlq", "consume"})
        self.assertEqual(syms["toDlq"]["status"], "new")
        self.assertNotIn("calls", syms["consume"], "the parser's working lists stay on disk")
        self.assertEqual([(e["from"].split(":")[-1], e["kind"], e["to"].split(":")[-1]) for e in body["map"]["anatomy"]["edges"]], [("consume", "calls", "toDlq")])
        self.assertEqual(self.raw("GET", f"/api/projects/{self.pid}/map")[1]["anatomy"], {"symbols": [], "edges": [], "runs": []})
        tool("add", "src/dlq.ts:toDlq")
        self.assertEqual(len(self.raw("GET", f"/api/projects/{self.pid}/map")[1]["anatomy"]["symbols"]), 1)

    def test_diff_covers_only_the_explained_commits(self):
        status, body = self.raw("GET", f"/api/projects/{self.pid}/code?repo=jetstream-lib&path=src/consumer.ts&mode=diff&explain=alice-dlq")
        self.assertEqual(status, 200)
        self.assertIn("+  if (tries >= 5) toDlq();", body["text"])
        self.assertNotIn("local edit", body["text"])
        self.assertEqual(self.raw("GET", f"/api/projects/{self.pid}/code?repo=jetstream-lib&path=src/consumer.ts&mode=diff&explain=ghost")[0], 404)


class ExplainSeveralReposTests(HubTestCase):
    def test_each_repo_gets_the_diff_of_its_own_commits(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from test_explain import make_flow_demo
        root = os.path.realpath(tempfile.mkdtemp(prefix=".cvp-exr-", dir=os.path.expanduser("~")))
        self.addCleanup(shutil.rmtree, root, True)
        make_flow_demo(root)
        tool = lambda *a: subprocess.run([sys.executable, os.path.join(ROOT, "tools", "explain.py"), "--dir", root, *a], check=True, capture_output=True)
        tool("start", "alice", "--request", "what did @alicen change")
        tool("select", "alice", "--author", "alicen", "--all-repos")
        pid = self.raw("POST", "/api/projects/register", {"root": root})[1]["id"]
        listed = self.raw("GET", f"/api/projects/{pid}/explains")[1]["explains"][0]
        self.assertEqual(listed["repos"], ["shop-api", "inventory-worker"])
        body = self.raw("GET", f"/api/projects/{pid}/explains/alice")[1]
        self.assertEqual([p["repo"] for p in body["selection"]["parts"]], ["shop-api", "inventory-worker"])
        diff = lambda repo, path: self.raw("GET", f"/api/projects/{pid}/code?repo={repo}&path={path}&mode=diff&explain=alice")[1]["text"]
        self.assertIn("+// retry when the stock is locked", diff("shop-api", "src/orders/checkout.ts"))
        self.assertIn("+// retry when the stock is locked", diff("inventory-worker", "consumer/reserve.go"))
        self.assertEqual(diff("warehouse-sync", "sync/push.py"), "")


class HubUpgradeTests(unittest.TestCase):
    """After a plugin update, the old version's hub (still running for hours) is replaced."""

    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="cvp-up-")
        self.addCleanup(shutil.rmtree, self.home, True)
        saved = {k: os.environ.get(k) for k in ("VILLAGE_HOME", "VILLAGE_PORT")}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v) for k, v in saved.items()])
        self.port = free_port()
        os.environ["VILLAGE_HOME"], os.environ["VILLAGE_PORT"] = self.home, str(self.port)
        import common
        import hub
        self.common, self.hubmod = common, hub
        self.old = hub.serve(self.port, self.home, common.load_or_create_token())
        self.old.hub.version = "0.1.0"
        threading.Thread(target=self.old.serve_forever, daemon=True).start()
        common.STALE_HUB = None

    def test_an_idle_older_hub_is_replaced(self):
        self.assertEqual(self.common.hub_info()["version"], "0.1.0")
        self.assertTrue(self.common.ensure_hub())
        try:
            self.assertEqual(self.common.hub_info()["version"], self.common.VERSION)
            self.assertIsNone(self.common.STALE_HUB)
        finally:
            self.common.call("POST", "/api/shutdown", {})  # the hub ensure_hub started, in its own process
        deadline = time.time() + 5
        while self.common.hub_alive() and time.time() < deadline:
            time.sleep(0.1)
        self.assertFalse(self.common.hub_alive())


class DashboardToolTests(HubTestCase):
    """tools/dashboard.py prints the private link (it replaced the MCP server's dashboard_url)."""

    def tool(self, *args, cwd=None):
        return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "dashboard.py"), *args], capture_output=True, text=True,
                              cwd=cwd or self.project, env={**os.environ, "VILLAGE_HOME": self.home, "VILLAGE_PORT": str(self.port), "CLAUDE_PROJECT_DIR": ""})

    def test_the_link_opens_the_project_or_an_explanation(self):
        out = self.tool()
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertRegex(out.stdout.strip(), rf"^http://127\.0\.0\.1:{self.port}/\?t=[^#&]+#p-[0-9a-f]{{10}}$")
        self.assertRegex(self.tool("--explain", "alice-dlq").stdout.strip(), r"&view=explain&slug=alice-dlq#p-")
        self.assertEqual(self.tool("--explain", "../x").returncode, 2)

    def test_no_village_here(self):
        empty = tempfile.mkdtemp(prefix="cvp-none-")
        self.addCleanup(shutil.rmtree, empty, True)
        out = self.tool(cwd=empty)
        self.assertEqual(out.returncode, 2)
        self.assertIn("/village:explain sets it up", out.stderr)


if __name__ == "__main__":
    unittest.main()
