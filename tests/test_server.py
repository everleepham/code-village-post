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
        os.makedirs(os.path.join(cls.project, ".code-village", "steps"))
        cls.write(cls.project, "project.json", {"project": "demo", "repos": [{"name": "demo", "path": ".", "access": "write"}]})
        cls.write(cls.project, "state.json", {"version": 1, "active": True, "phase": "step", "step": {"current": 2, "total": 4},
                                              "agents": {"coder": {"status": "working", "note": "step 2"}}})
        with open(os.path.join(cls.project, ".code-village", "qa-log.md"), "w", encoding="utf-8") as f:
            f.write("# Q&A log\n\n## 2026-12-06T16:00Z · step · step 1\n**Hỏi:** Tại sao?\n**Trả lời:** Vì vậy.\n"
                    "\n## 2026-12-07T09:00Z · step · step 2\n**Q:** Why a key?\n**A:** So a retry refunds once.\n")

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
        self.assertIn(b"Village", body)

    def test_register_rejects_non_projects(self):
        self.assertEqual(self.raw("POST", "/api/projects/register", {"root": self.home})[0], 400)

    def test_project_detail_reads_records(self):
        status, reg = self.raw("POST", "/api/projects/register", {"root": self.project})
        self.assertEqual(status, 200)
        status, detail = self.raw("GET", f"/api/projects/{reg['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(detail["state"]["step"]["current"], 2)
        self.assertEqual(detail["qa"][0]["q"], "Tại sao?")  # old markers still read
        self.assertEqual(detail["qa"][1], {"when": "2026-12-07T09:00Z · step · step 2", "q": "Why a key?", "a": "So a retry refunds once."})
        self.assertEqual(detail["explain_language"], "English")  # default when project.json has no language
        projects = self.raw("GET", "/api/projects")[1]["projects"]
        self.assertTrue(any(p["id"] == reg["id"] for p in projects))

    def test_records_endpoint_only_serves_known_files(self):
        pid = self.raw("POST", "/api/projects/register", {"root": self.project})[1]["id"]
        self.assertEqual(self.raw("GET", f"/api/projects/{pid}/records/../project.json")[0], 404)
        self.assertEqual(self.raw("GET", f"/api/projects/{pid}/records/state.json")[0], 404)

    def test_codebase_tour_is_served_once_written(self):
        pid = self.raw("POST", "/api/projects/register", {"root": self.project})[1]["id"]
        self.assertFalse(self.raw("GET", f"/api/projects/{pid}")[1]["tour_ready"])
        self.assertEqual(self.raw("GET", f"/api/projects/{pid}/records/tour.md")[0], 404)
        with open(os.path.join(self.project, ".code-village", "tour.md"), "w", encoding="utf-8") as f:
            f.write("# Codebase tour\nRefund service runs a refund.\n")
        self.assertTrue(self.raw("GET", f"/api/projects/{pid}")[1]["tour_ready"])
        status, body = self.raw("GET", f"/api/projects/{pid}/records/tour.md")
        self.assertEqual(status, 200)
        self.assertIn("Refund service", body["text"] if isinstance(body, dict) else body)

    def test_idea_reviews_are_listed_and_served(self):
        pid = self.raw("POST", "/api/projects/register", {"root": self.project})[1]["id"]
        for n in (2, 1, 10):
            with open(os.path.join(self.project, ".code-village", f"idea-review-{n}.md"), "w", encoding="utf-8") as f:
                f.write(f"# Idea review {n}\n")
        self.assertEqual(self.raw("GET", f"/api/projects/{pid}")[1]["idea_reviews"], ["idea-review-1.md", "idea-review-2.md", "idea-review-10.md"])
        self.assertEqual(self.raw("GET", f"/api/projects/{pid}/records/idea-review-2.md")[0], 200)

    def test_patch_cards_are_served_like_step_cards(self):
        pid = self.raw("POST", "/api/projects/register", {"root": self.project})[1]["id"]
        os.makedirs(os.path.join(self.project, ".code-village", "steps"), exist_ok=True)
        with open(os.path.join(self.project, ".code-village", "steps", "patch-01.md"), "w", encoding="utf-8") as f:
            f.write("# Patch 1\n")
        self.assertIn("patch-01.md", self.raw("GET", f"/api/projects/{pid}")[1]["step_cards"])
        self.assertEqual(self.raw("GET", f"/api/projects/{pid}/records/steps/patch-01.md")[0], 200)
        self.assertEqual(self.raw("GET", f"/api/projects/{pid}/records/steps/other-01.md")[0], 404)

    def test_gate_flow_question_answer_decision(self):
        status, opened = self.raw("POST", "/api/gates", {"project_root": self.project, "kind": "step", "step": 2,
                                                          "title": "Step 2", "summary": "**hi**", "choices": ["approve", "changes", "revert"]})
        self.assertEqual(status, 200)
        gid = opened["gate_id"]
        self.assertEqual(self.raw("GET", f"/api/gates/{gid}/wait?timeout=1")[1]["status"], "pending")

        self.assertEqual(self.raw("POST", f"/api/gates/{gid}/question", {"text": "Vì sao?"})[0], 200)
        self.assertEqual(self.raw("GET", f"/api/gates/{gid}/wait?timeout=1")[1], {"status": "question", "text": "Vì sao?"})
        self.raw("POST", f"/api/gates/{gid}/answer", {"question": "Vì sao?", "answer": "Vì thế."})

        self.assertEqual(self.raw("POST", f"/api/gates/{gid}/decision", {"decision": "changes"})[0], 400)  # needs text
        self.assertEqual(self.raw("POST", f"/api/gates/{gid}/decision", {"decision": "stop"})[0], 400)  # not a choice

        result = {}
        waiter = threading.Thread(target=lambda: result.update(self.raw("GET", f"/api/gates/{gid}/wait?timeout=5")[1]))
        waiter.start()
        time.sleep(0.3)
        self.assertEqual(self.raw("POST", f"/api/gates/{gid}/decision", {"decision": "approve"})[0], 200)
        waiter.join(6)
        self.assertEqual(result["status"], "decided")
        self.assertEqual(result["decision"], "approve")
        # waiting again still reports the decision instead of hanging
        self.assertEqual(self.raw("GET", f"/api/gates/{gid}/wait?timeout=1")[1]["decision"], "approve")
        self.assertEqual(self.raw("POST", f"/api/gates/{gid}/decision", {"decision": "approve"})[0], 409)

    def test_questions_gate_collects_answers_with_defaults(self):
        self.assertEqual(self.raw("POST", "/api/gates", {"project_root": self.project, "kind": "questions", "title": "Q", "summary": ""})[0], 400)
        gid = self.raw("POST", "/api/gates", {"project_root": self.project, "kind": "questions", "title": "Questions round 1", "summary": "GROUP: Inputs",
                                             "questions": [{"id": "Q1", "text": "Empty key?", "why": "x", "default": "400"},
                                                           {"id": "Q2", "text": "Key length?", "default": "255"}]})[1]["gate_id"]
        pid = self.common.project_id(self.project)
        gate = self.raw("GET", f"/api/projects/{pid}")[1]["gate"]
        self.assertEqual(gate["choices"], ["answer"])
        self.assertEqual(self.raw("POST", f"/api/gates/{gid}/decision", {"decision": "approve"})[0], 400)
        self.assertEqual(self.raw("POST", f"/api/gates/{gid}/decision", {"decision": "answer", "answers": {"Q1": "return 422"}})[0], 200)
        got = self.raw("GET", f"/api/gates/{gid}/wait?timeout=1")[1]
        self.assertEqual(got["answers"], {"Q1": "return 422", "Q2": "default"})

    def test_new_gate_supersedes_old_one(self):
        g1 = self.raw("POST", "/api/gates", {"project_root": self.project, "kind": "plan", "title": "a", "summary": ""})[1]["gate_id"]
        g2 = self.raw("POST", "/api/gates", {"project_root": self.project, "kind": "plan", "title": "b", "summary": ""})[1]["gate_id"]
        self.assertEqual(self.raw("GET", f"/api/gates/{g1}/wait?timeout=1")[1]["status"], "superseded")
        pid = self.common.project_id(self.project)
        self.assertEqual(self.raw("GET", f"/api/projects/{pid}")[1]["gate"]["id"], g2)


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
        self.write(self.repo, "project.json", {"project": "code", "feature_branch": "main", "repos": [{"name": "svc", "path": ".", "access": "write"}]})
        self.write(self.repo, "map.json", {"version": 1, "tasks": [{"id": "t1"}], "current_task": "t1", "nodes": [], "edges": []})
        self.pid = self.raw("POST", "/api/projects/register", {"root": self.repo})[1]["id"]

    def code(self, query):
        return self.raw("GET", f"/api/projects/{self.pid}/code?{query}")

    def test_map_is_served(self):
        self.assertEqual(self.raw("GET", f"/api/projects/{self.pid}/map")[1]["current_task"], "t1")

    def test_file_and_diff(self):
        status, body = self.code("repo=svc&path=internal/handler.go&mode=file")
        self.assertEqual(status, 200)
        self.assertIn("func check()", body["text"])
        status, body = self.code("repo=svc&path=internal/handler.go&mode=diff")
        self.assertIn("+func check() {}", body["text"])
        status, body = self.code("repo=svc&path=internal/idem.go&mode=diff")
        self.assertTrue(body["text"].startswith("@@ new file"))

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

    def test_a_hub_with_a_letter_waiting_keeps_running(self):
        root = tempfile.mkdtemp(prefix="cvp-up-proj-")
        self.addCleanup(shutil.rmtree, root, True)
        os.makedirs(os.path.join(root, ".code-village"))
        with open(os.path.join(root, ".code-village", "project.json"), "w") as f:
            json.dump({"project": "p", "repos": []}, f)
        self.common.call("POST", "/api/gates", {"project_root": root, "kind": "final", "title": "Merge?", "summary": "s", "choices": ["approve"]})
        self.assertTrue(self.common.hub_info()["busy"])
        with self.assertRaises(Exception) as refused:
            self.common.call("POST", "/api/shutdown", {})
        self.assertEqual(getattr(refused.exception, "code", None), 409)
        self.assertTrue(self.common.ensure_hub())
        self.assertEqual(self.common.hub_info()["version"], "0.1.0")
        self.assertEqual(self.common.STALE_HUB, ("0.1.0", "busy"))
        self.old.hub.stop()


class McpTests(HubTestCase):
    def rpc(self, proc, message):
        proc.stdin.write(json.dumps(message) + "\n")
        proc.stdin.flush()
        if "id" not in message:
            return None
        return json.loads(proc.stdout.readline())

    def test_protocol_and_gate_tools(self):
        env = {**os.environ, "CLAUDE_PROJECT_DIR": self.project}
        proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "server", "mcp_server.py")], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        try:
            init = self.rpc(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                   "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}})
            self.assertEqual(init["result"]["serverInfo"]["name"], "village-post")
            self.rpc(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})
            names = [t["name"] for t in self.rpc(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]]
            self.assertEqual(names, ["dashboard_url", "gate_open", "gate_wait", "gate_answer", "gate_close"])

            def call(i, name, args):
                r = self.rpc(proc, {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]
                return r["isError"], json.loads(r["content"][0]["text"])

            err, url = call(3, "dashboard_url", {})
            self.assertFalse(err, url)
            self.assertIn(f"127.0.0.1:{self.port}/?t=", url["url"])
            err, url = call(8, "dashboard_url", {"explain": "alice-dlq"})
            self.assertFalse(err, url)
            self.assertRegex(url["url"], r"/\?t=[^#&]+&view=explain&slug=alice-dlq#p-[0-9a-f]{10}$")
            self.assertTrue(call(9, "dashboard_url", {"explain": "../x"})[0])
            err, opened = call(4, "gate_open", {"kind": "final", "title": "Merge?", "summary": "scores", "choices": ["approve", "changes", "stop"]})
            self.assertFalse(err, opened)
            gid = opened["gate_id"]
            threading.Timer(0.5, lambda: self.raw("POST", f"/api/gates/{gid}/decision", {"decision": "approve"})).start()
            err, waited = call(5, "gate_wait", {"gate_id": gid, "timeout_seconds": 5})
            self.assertEqual(waited["decision"], "approve")
            err, bad = call(6, "gate_wait", {"gate_id": "../../x"})
            self.assertTrue(err)
            unknown = self.rpc(proc, {"jsonrpc": "2.0", "id": 7, "method": "nope"})
            self.assertEqual(unknown["error"]["code"], -32601)
        finally:
            proc.stdin.close()
            proc.wait(5)
            proc.stdout.close()
            proc.stderr.close()


if __name__ == "__main__":
    unittest.main()
