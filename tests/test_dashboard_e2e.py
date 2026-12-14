"""Browser test of the live dashboard against a real hub.

Skipped unless Playwright and a Chromium build are installed:
    pip install playwright && playwright install chromium
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@unittest.skipIf(sync_playwright is None, "playwright not installed")
class DashboardE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.mkdtemp(prefix="cvp-e2e-")
        cls.port = free_port()
        os.environ["VILLAGE_HOME"], os.environ["VILLAGE_PORT"] = cls.home, str(cls.port)
        import common
        import hub
        cls.common = common
        cls.token = common.load_or_create_token()
        cls.server = hub.serve(cls.port, cls.home, cls.token)
        cls.hub = cls.server.hub
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.root = os.path.join(cls.home, "payment-service")
        rec = os.path.join(cls.root, ".code-village")
        os.makedirs(os.path.join(rec, "steps"))
        with open(os.path.join(rec, "project.json"), "w") as f:
            json.dump({"project": "payment-refund", "repos": [{"name": "payment-service", "path": ".", "access": "write"}]}, f)
        with open(os.path.join(rec, "state.json"), "w") as f:
            json.dump({"version": 1, "active": True, "task": "idempotent-refunds", "phase": "step", "step": {"current": 3, "total": 6},
                       "agents": {"coder": {"status": "working", "note": "step 3"}, "explainer": {"status": "idle"}}}, f)
        with open(os.path.join(rec, "plan.md"), "w") as f:
            f.write("# Plan\n\n| ID | Scenario |\n|---|---|\n| T1 | empty key |\n")
        cls.make_code_map()
        cls.hub.register(cls.root)
        try:
            cls.pw = sync_playwright().start()
            cls.browser = cls.pw.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
        except Exception as exc:  # pragma: no cover - no browser build available
            cls.server.shutdown()
            raise unittest.SkipTest(f"no Chromium for Playwright: {exc}")

    @classmethod
    def make_code_map(cls):
        """A git repo with one changed file, one new file, and a map of two tasks."""
        def git(*args):
            subprocess.run(["git", "-C", cls.root, "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)
        git("init", "-q", "-b", "main")
        os.makedirs(os.path.join(cls.root, "src"))
        with open(os.path.join(cls.root, "src", "service.py"), "w") as f:
            f.write("def refund(order):\n    return order\n")
        with open(os.path.join(cls.root, ".gitignore"), "w") as f:
            f.write(".code-village/\n")
        git("add", "-A")
        git("commit", "-qm", "init")
        with open(os.path.join(cls.root, "src", "service.py"), "w") as f:
            f.write("def refund(order, key):\n    return order\n")
        with open(os.path.join(cls.root, "src", "keys.py"), "w") as f:
            f.write("STORE = {}\n")
        tool = [sys.executable, os.path.join(ROOT, "tools", "map.py"), "--dir", cls.root]
        for args in (["begin-task", "refund-emails"],
                     ["node", "svc", "--label", "Refund service", "--kind", "module", "--repo", "payment-service", "--files", "src/service.py", "--why", "Runs a refund", "--existing"],
                     ["node", "db", "--label", "Refunds table", "--kind", "db", "--why", "Stores refunds", "--existing"],
                     ["edge", "svc", "db", "--label", "writes", "--existing"], ["layout"],
                     ["node", "mail", "--label", "Refund emails", "--kind", "module", "--why", "Emails the customer"],
                     ["edge", "svc", "mail", "--label", "notifies"],
                     ["begin-task", "idempotent-refunds"],
                     ["node", "keys", "--label", "Idempotency keys", "--kind", "module", "--repo", "payment-service", "--files", "src/keys.py", "--why", "Refund once per key"],
                     ["edge", "svc", "keys", "--label", "checks"], ["changed", "svc"],
                     ["node", "store", "--label", "Key store", "--kind", "db", "--planned", "--why", "Keeps keys"], ["layout"]):
            subprocess.run(tool + args, check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        shutil.rmtree(cls.home, True)

    def open_page(self, path="paper.html", ready="#rooms .room"):
        page = self.browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"http://127.0.0.1:{self.port}/{path}?t={self.token}#p-{self.common.project_id(self.root)}")
        page.wait_for_selector(ready, timeout=15000)
        self.addCleanup(page.close)
        return page, errors

    def test_token_is_removed_from_the_address_bar(self):
        page, errors = self.open_page()
        self.assertNotIn("t=", page.url)
        self.assertEqual(errors, [])

    def test_step_gate_question_answer_and_stamp(self):
        _, g = self.hub.create_gate({"project_root": self.root, "kind": "step", "step": 3, "title": "Add idempotency key",
                                     "summary": "**What:** reject duplicates\n\n| Tests | 12/12 |\n|---|---|", "choices": ["approve", "changes", "revert"]})
        gid = g["gate_id"]
        page, errors = self.open_page()
        page.wait_for_selector("text=Add idempotency key")
        page.fill("#askI", "Sao lại dùng SetNX?")
        page.click("#askB")
        self.assertEqual(self.hub.wait(gid, 3)[1], {"status": "question", "text": "Sao lại dùng SetNX?"})
        self.hub.answer(gid, {"answer": "Vì **SetNX** là nguyên tử."})
        page.wait_for_selector("#chat >> text=nguyên tử", timeout=5000)

        page.click("text=RETURN TO SENDER")
        page.click("text=SEND BACK")  # empty note is refused
        self.assertEqual(self.hub.gates[gid]["status"], "open")
        page.fill("#lNote", "Use a 48h TTL")
        page.click("text=SEND BACK")
        result = self.hub.wait(gid, 3)[1]
        self.assertEqual((result["decision"], result["text"]), ("changes", "Use a 48h TTL"))
        self.assertEqual(errors, [])

    def test_patch_gate_is_a_patch_letter(self):
        _, g = self.hub.create_gate({"project_root": self.root, "kind": "patch", "step": 1, "title": "Patch 1: raise Readability",
                                     "summary": "**In short:** two long functions are split.", "choices": ["approve", "changes", "revert"]})
        page, errors = self.open_page()
        page.wait_for_selector("text=Patch 1: raise Readability")
        self.assertEqual(page.text_content("#lKind").strip(), "PATCH")
        self.assertEqual(page.text_content("#lNo").strip(), "P1")
        self.assertIn("Evaluator", page.text_content("#lFrom"))
        page.click("text=APPROVED")
        self.assertEqual(self.hub.wait(g["gate_id"], 3)[1]["decision"], "approve")
        self.assertEqual(errors, [])

    def test_plan_gate_takes_the_humans_own_idea(self):
        _, g = self.hub.create_gate({"project_root": self.root, "kind": "plan", "title": "Plan & tests",
                                     "summary": "| | A | B |\n|---|---|---|", "choices": ["approve", "changes", "idea"]})
        page, errors = self.open_page()
        page.wait_for_selector("text=MY IDEA")
        page.click("text=MY IDEA")
        self.assertIn("Your own approach", page.get_attribute("#lNote", "placeholder"))
        page.click("text=SEND MY IDEA")  # empty idea is refused
        self.assertEqual(self.hub.gates[g["gate_id"]]["status"], "open")
        page.fill("#lNote", "Keep the keys in the refunds table with a unique index")
        page.click("text=SEND MY IDEA")
        result = self.hub.wait(g["gate_id"], 3)[1]
        self.assertEqual((result["decision"], result["text"]), ("idea", "Keep the keys in the refunds table with a unique index"))
        self.assertEqual(errors, [])

    def test_questions_gate_form(self):
        _, g = self.hub.create_gate({"project_root": self.root, "kind": "questions", "title": "Questions round 1", "summary": "GROUP: Inputs",
                                     "questions": [{"id": "Q1", "text": "Empty key?", "why": "handler.go:40", "default": "400"},
                                                   {"id": "Q2", "text": "Max length?", "default": "255"}]})
        page, errors = self.open_page()
        page.wait_for_selector("text=Questions round 1")
        page.fill("#qa0", "Return 422 with a clear message")
        page.click("text=SEND ANSWERS")
        result = self.hub.wait(g["gate_id"], 3)[1]
        self.assertEqual(result["answers"], {"Q1": "Return 422 with a clear message", "Q2": "default"})
        self.assertEqual(errors, [])

    def test_snow_globe_view_loads_and_stamps(self):
        _, g = self.hub.create_gate({"project_root": self.root, "kind": "step", "step": 3, "title": "Globe letter",
                                     "summary": "**What:** x", "choices": ["approve", "changes", "revert"]})
        page, errors = self.open_page(path="", ready="#side #lT")
        if page.url.split("#")[0].endswith("paper.html"):
            self.skipTest("no WebGL in this browser: the page fell back to the paper view")
        page.wait_for_selector(".plq >> text=payment-refund", state="attached", timeout=15000)
        page.wait_for_selector("#lT >> text=Globe letter", timeout=15000)
        page.click("text=APPROVED")
        self.assertEqual(self.hub.wait(g["gate_id"], 5)[1]["decision"], "approve")
        self.assertEqual(errors, [])

    def test_view_switch_keeps_the_token(self):
        page, errors = self.open_page(path="", ready="#side #lT")
        if not page.url.split("#")[0].endswith("paper.html"):
            page.click("#viewPaper")
            page.wait_for_url("**/paper.html*")
        page.wait_for_selector("#rooms .room")
        self.assertTrue(page.locator("#banner").is_hidden())
        page.click("#view3d")
        page.wait_for_selector("#side #lT")
        self.assertEqual(errors, [])

    def test_scores_include_no_collateral_damage(self):
        state_path = os.path.join(self.root, ".code-village", "state.json")
        with open(state_path) as f:
            original = f.read()
        state = json.loads(original)
        state["scores"] = {"round": 1, "fit": 9, "security": 9, "readability": 10, "reuse": 9, "flow": 9, "practicality": 9, "impact": 3, "all_pass": False}
        with open(state_path, "w") as f:
            json.dump(state, f)
        self.addCleanup(lambda: open(state_path, "w").write(original))
        page, errors = self.open_page()
        page.wait_for_selector("#scores >> text=No collateral damage")
        self.assertEqual(page.locator("#scores b.lo").all_inner_texts(), ["3"])
        self.assertEqual(errors, [])

    def test_records_open_in_a_dialog(self):
        page, errors = self.open_page()
        page.click("#links >> text=Plan & tests")
        page.wait_for_selector("#modal.open >> text=empty key")
        self.assertEqual(errors, [])

    def test_help_desk_follows_the_explanation_language(self):
        page, errors = self.open_page()
        page.wait_for_selector("#explainLang >> text=ENGLISH")
        path = os.path.join(self.root, ".code-village", "project.json")
        with open(path) as f:
            original = f.read()
        self.addCleanup(lambda: open(path, "w").write(original))
        project = json.loads(original)
        for value, label, code in (("vi", "TIẾNG VIỆT", "vi"), ("Français", "FRANÇAIS", "fr"), ("Klingon", "KLINGON", None)):
            project["language"] = {"work": "en", "explain": value}
            with open(path, "w") as f:
                json.dump(project, f)
            page.wait_for_selector(f"#explainLang >> text={label}", timeout=8000)
            self.assertEqual(page.locator("#chat").get_attribute("lang"), code)
        self.assertEqual(errors, [])

    def test_code_map_shows_nodes_code_and_a_foldable_legend(self):
        page, errors = self.open_page()
        page.evaluate("localStorage.removeItem('village-legend')")
        page.click("#mapBtn")
        page.wait_for_selector("#mapView:not([hidden]) .mv-node")
        self.assertEqual(page.locator(".mv-node").count(), 5)
        # the first pick is the new node of the current task, shown as a diff of a new file
        page.wait_for_selector("#mvName >> text=Idempotency keys")
        page.wait_for_selector("#mvSrc .add >> text=STORE = {}")
        # legend lists the tasks, folds, and stays folded after a reload
        rows = page.locator("#mvRows .mv-lg").all_inner_texts()
        self.assertEqual(rows[:3], ["Existing code", "refund-emails", "idempotent-refunds (now)"])
        page.click("#mvLegend summary")
        self.assertFalse(page.locator("#mvRows").is_visible())
        page.wait_for_function("localStorage.getItem('village-legend') === 'closed'")
        page.reload()
        page.wait_for_selector("#rooms .room")
        page.click("#mapBtn")
        page.wait_for_selector(".mv-node")
        self.assertFalse(page.locator("#mvRows").is_visible())
        page.click("#mvLegend summary")
        self.assertTrue(page.locator("#mvRows").is_visible())
        # a changed node opens on its diff; File shows the whole file
        page.click('.mv-node[data-id="svc"]')
        page.wait_for_selector("#mvSrc .del >> text=def refund(order):")
        page.click("#mvFile")
        page.wait_for_selector("#mvSrc div:not(.add):not(.del) >> text=def refund(order, key):")
        # an existing, unchanged node has no diff; a planned one has no code yet
        page.click('.mv-node[data-id="db"]')
        page.wait_for_selector("#mvSrc >> text=No files recorded")
        page.click('.mv-node[data-id="store"]')
        page.wait_for_selector("#mvSrc >> text=planned for a later step")
        page.click("#mvTask")
        self.assertEqual(page.locator("#mvTask").get_attribute("aria-pressed"), "true")
        page.keyboard.press("Escape")
        self.assertTrue(page.locator("#mapView").is_hidden())
        self.assertEqual(errors, [])

    def test_explain_view_shows_their_part_and_the_technology_panel(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from test_explain import make_demo
        root = os.path.join(self.home, "jetstream-lib")
        os.makedirs(root)
        make_demo(root)
        run = lambda tool, *a: subprocess.run([sys.executable, os.path.join(ROOT, "tools", tool), "--dir", root, *a], check=True, capture_output=True)
        run("explain.py", "start", "alice-dlq", "--request", "explain what @alicen added")
        run("explain.py", "select", "alice-dlq", "--author", "alicen")
        m = ("--map", ".code-village/explain/alice-dlq/map.json")
        for args in (["begin-task", "alice-dlq"],
                     ["node", "consumer", "--label", "Consumer loop", "--kind", "module", "--files", "src/consumer.ts", "--why", "Runs handlers", "--existing"],
                     ["node", "stream", "--label", "JetStream stream", "--kind", "external", "--why", "Keeps messages", "--existing"],
                     ["edge", "stream", "consumer", "--label", "delivers", "--existing"], ["layout"],
                     ["node", "dlq", "--label", "Dead letter queue", "--kind", "module", "--files", "src/dlq.ts", "--why", "Parks failing messages"],
                     ["edge", "consumer", "dlq", "--label", "5 failures"], ["changed", "consumer"], ["layout"]):
            run("map.py", *m, *args)
        run("explain.py", "domain", "alice-dlq", "--topic", "NATS JetStream", "--what", "A message system that keeps messages until a consumer says it handled them.")
        run("explain.py", "feature", "alice-dlq", "--id", "max-deliver", "--name", "Max deliveries", "--plain", "How many times a message is tried before it gives up.",
            "--nodes", "consumer,dlq", "--focus")
        run("explain.py", "feature", "alice-dlq", "--id", "streams", "--name", "Streams", "--plain", "Where messages are kept.", "--nodes", "stream")
        run("explain.py", "note", "alice-dlq", "--node", "dlq", "--text", "New: messages that fail 5 times wait here.", "--features", "max-deliver")
        with open(os.path.join(root, ".code-village", "explain", "alice-dlq", "explanation.md"), "w") as f:
            f.write("## In short\nAlice added a dead letter queue.\n")
        self.hub.register(root)

        page = self.browser.new_page(viewport={"width": 1440, "height": 900})
        self.addCleanup(page.close)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"http://127.0.0.1:{self.port}/paper.html?t={self.token}&view=explain&slug=alice-dlq#p-{self.common.project_id(root)}")
        page.wait_for_selector("#mapView:not([hidden]) .mv-node", timeout=15000)
        self.assertIn("view=explain", page.url)
        self.assertNotIn("t=", page.url.split("?", 1)[1])
        # opens on the overview, with the technology panel on top
        page.wait_for_selector("#mvMd >> text=Alice added a dead letter queue.")
        self.assertEqual(page.locator("#mvDomTitle").inner_text(), "About NATS JetStream")
        self.assertEqual(page.locator("#mvFeats .feat").first.inner_text(), "✓ Max deliveries")
        self.assertIn("added by Alice Nguyen", " ".join(page.locator("#mvRows .mv-lg").all_inner_texts()))
        # a feature chip explains itself and dims the parts that do not use it
        page.click('#mvFeats .feat[data-f="streams"]')
        page.wait_for_selector("#mvFeatPlain >> text=Where messages are kept.")
        self.assertIn("dim", page.locator('.mv-node[data-id="dlq"]').get_attribute("class"))
        page.click('#mvFeats .feat[data-f="streams"]')
        self.assertNotIn("dim", page.locator('.mv-node[data-id="dlq"]').get_attribute("class"))
        # a node shows its note and the diff of the explained commits only
        page.click('.mv-node[data-id="dlq"]')
        page.wait_for_selector("#mvNote >> text=messages that fail 5 times wait here")
        page.click('.mv-node[data-id="consumer"]')
        page.wait_for_selector("#mvSrc .add >> text=if (tries >= 5) toDlq();")
        # an explanation made before the anatomy existed says how to get one
        page.click("#mvAnat")
        page.wait_for_selector(".an-empty")
        self.assertIn("/village:explain simulate alice-dlq", page.locator(".an-empty").inner_text())
        self.assertIn("/village:explain simulate alice-dlq", page.locator(".an-norun").inner_text())
        self.assertEqual(errors, [])

    def test_a_flow_across_repos_has_one_lane_per_repo_and_numbered_steps(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from test_explain import build_flow_explanation
        root = os.path.join(self.home, "shop")
        os.makedirs(root)
        build_flow_explanation(root)
        self.hub.register(root)
        page = self.browser.new_page(viewport={"width": 1440, "height": 900})
        self.addCleanup(page.close)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"http://127.0.0.1:{self.port}/paper.html?t={self.token}&view=explain&slug=sync-inventory#p-{self.common.project_id(root)}")
        page.wait_for_selector("#mapView:not([hidden]) .mv-node", timeout=15000)
        self.assertEqual(page.locator(".mv-lane text").all_text_contents(), ["shop-api", "outside the repos", "inventory-worker", "warehouse-sync"])
        self.assertEqual(sorted(page.locator(".mv-step text").all_text_contents()), ["1", "2", "3", "4", "5"])
        self.assertIn("shop-api: 2 paths", page.locator("#mvWhy").inner_text())
        rows = " ".join(page.locator("#mvRows .mv-lg").all_inner_texts())
        self.assertIn("in the sync inventory flow", rows)
        self.assertNotIn("changed by", rows)
        self.assertEqual(page.locator("#mvTask").inner_text(), "Flow only")
        # a part of the flow opens on its file in its own repo: there are no commits to diff
        page.click('.mv-node[data-id="reserve"]')
        page.wait_for_selector("#mvName >> text=in the sync inventory flow")
        page.wait_for_selector("#mvSrc >> text=func Reserve")
        self.assertTrue(page.locator("#mvDiff").is_disabled())
        self.assertEqual(page.locator("#mvInfo").inner_text(), "as the code is today")
        page.click('.mv-node[data-id="stock-api"]')
        page.wait_for_selector("#mvSrc >> text=def put_stock(request):")
        self.assertEqual(errors, [])

    def test_the_anatomy_shows_functions_and_opens_the_code_at_their_line(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from test_anatomy import GO
        root = os.path.join(self.home, "inventory")
        for rel, text in GO.items():
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            with open(os.path.join(root, rel), "w") as f:
                f.write(text)
        os.makedirs(os.path.join(root, ".code-village"))
        with open(os.path.join(root, ".code-village", "project.json"), "w") as f:
            json.dump({"project": "inventory", "repos": [{"name": "inventory", "path": ".", "access": "read"}]}, f)
        run = lambda tool, *a: subprocess.run([sys.executable, os.path.join(ROOT, "tools", tool), "--dir", root, *a], check=True, capture_output=True)
        run("map.py", "begin-task", "t1")
        run("map.py", "node", "worker", "--label", "Reserve worker", "--kind", "module", "--files", "consumer/worker.go", "--why", "Reserves stock")
        run("map.py", "node", "store", "--label", "Stock store", "--kind", "db", "--files", "store/store.go", "--why", "Keeps counts")
        run("map.py", "layout")
        run("anatomy.py", "add", "consumer/worker.go:Worker", "consumer/worker.go:Worker.handle", "consumer/worker.go:Worker.Reserve", "--node", "worker")
        run("anatomy.py", "add", "store/store.go:Store", "store/postgres.go:PgStore", "--node", "store")
        run("anatomy.py", "auto")
        self.hub.register(root)
        page = self.browser.new_page(viewport={"width": 1440, "height": 900})
        self.addCleanup(page.close)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"http://127.0.0.1:{self.port}/paper.html?t={self.token}&view=map#p-{self.common.project_id(root)}")
        page.wait_for_selector("#mapView:not([hidden]) .mv-node", timeout=15000)
        page.click("#mvAnat")
        page.wait_for_selector(".an-card")
        self.assertTrue(page.locator("#mvSvg").is_hidden())
        self.assertEqual(sorted(page.locator(".an-card header b").all_inner_texts()), ["postgres.go", "store.go", "worker.go"])
        self.assertIn("5 symbols", page.locator(".an-count").inner_text())
        kinds = {e.get_attribute("class").split()[1] for e in page.locator(".an-edge").all()}
        self.assertEqual(kinds, {"k-calls", "k-implements", "k-uses"})
        reserve = '.an-row[data-id$="consumer/worker.go:Worker.Reserve"]'
        page.hover(reserve)
        self.assertIn("lit", page.locator("#anCanvas").get_attribute("class"))
        self.assertIn("near", page.locator('.an-row[data-id$="store/store.go:Store"]').get_attribute("class"), "what it calls lights up")
        page.click(reserve)
        page.wait_for_selector("#mvSrc div.hl")
        self.assertEqual(page.locator("#mvSrc div.hl").first.get_attribute("data-n"), "16")
        self.assertEqual(page.locator("#mvSrc div.hl").count(), 6)
        self.assertIn("consumer/worker.go:16", page.locator("#mvWhy").inner_text())
        page.select_option("#anFocus", "store")
        self.assertEqual(sorted(page.locator(".an-card header b").all_inner_texts()), ["postgres.go", "store.go", "worker.go"], "the store's part and what touches it")
        page.click("#mvAnat")
        self.assertTrue(page.locator("#mvSvg").is_visible())
        # a part clicked on the map opens the anatomy on that part
        page.click('.mv-node[data-id="worker"]')
        page.click("#mvAnat")
        page.wait_for_selector(".an-card")
        self.assertEqual(page.locator("#anFocus").input_value(), "worker")
        self.assertEqual(sorted(page.locator(".an-card header b").all_inner_texts()), ["store.go", "worker.go"], "PgStore does not touch the worker")
        self.assertEqual(errors, [])

    def test_simulate_plays_the_steps_and_stops_where_the_code_stops(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from test_anatomy import NATS
        root = os.path.join(self.home, "orders")
        for rel, text in NATS.items():
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            with open(os.path.join(root, rel), "w") as f:
                f.write(text)
        os.makedirs(os.path.join(root, ".code-village"))
        with open(os.path.join(root, ".code-village", "project.json"), "w") as f:
            json.dump({"project": "orders", "repos": [{"name": "orders", "path": ".", "access": "read"}]}, f)
        A = lambda *a: subprocess.run([sys.executable, os.path.join(ROOT, "tools", "anatomy.py"), "--dir", root, *a], check=True, capture_output=True)
        run = lambda *a: subprocess.run([sys.executable, os.path.join(ROOT, "tools", "map.py"), "--dir", root, *a], check=True, capture_output=True)
        run("begin-task", "t1")
        run("node", "app", "--label", "Orders app", "--kind", "module", "--files", "cmd/main.go,cmd/stream.go", "--why", "Publishes orders")
        run("layout")
        A("add", "cmd/main.go:main", "cmd/stream.go:SetupStream", "cmd/stream.go:Publish", "--node", "app")
        A("auto")
        A("service", "stream ORDERS", "--evidence", "cmd/stream.go:4", "--match", "ORDERS", "--what", "stream")
        A("run", "order", "--title", "An order is published")
        A("step", "order", "--at", "main", "--kind", "start", "--text", "The app starts.")
        A("step", "order", "--at", "main", "--kind", "call", "--to", "Publish", "--carries", "orders.created", "--text", "main publishes an order.")
        A("step", "order", "--at", "Publish", "--kind", "send", "--to", "stream ORDERS", "--line", "9", "--text", "The stream keeps it.")
        A("step", "order", "--at", "stream ORDERS", "--kind", "stop", "--text", "Nothing in this code reads ORDERS: there is no consumer.")
        self.hub.register(root)
        page = self.browser.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
        self.addCleanup(page.close)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"http://127.0.0.1:{self.port}/paper.html?t={self.token}&view=map&anatomy=1#p-{self.common.project_id(root)}")
        page.wait_for_selector(".an-card")
        self.assertIn("Outside the code", page.locator(".an-card.outside header").inner_text())
        page.click("#anSim")
        page.wait_for_selector("#anSimBox:not([hidden])")
        page.click("#anPause")
        self.assertIn("Step 1 of 4", page.locator("#anSimBox").inner_text())
        self.assertIn("sim-at", page.locator('.an-row[data-id$="cmd/main.go:main"]').get_attribute("class"))
        page.click("#anNext")
        self.assertIn("Step 2 of 4", page.locator("#anSimBox").inner_text())
        self.assertEqual(page.locator(".an-token text").text_content(), "orders.created")
        self.assertIn("sim-to", page.locator('.an-row[data-id$="cmd/stream.go:Publish"]').get_attribute("class"))
        page.wait_for_selector("#mvSrc div.hl2")
        self.assertEqual(page.locator("#mvSrc div.hl2").get_attribute("data-n"), "7", "the code follows the step to the line of the call")
        page.click("#anNext"); page.click("#anNext")
        self.assertIn("the code stops here", page.locator("#anSimBox").inner_text().lower())
        self.assertIn("no consumer", page.locator("#anSimBox").inner_text())
        self.assertIn("stop", page.locator("#anSimBox").get_attribute("class"))
        self.assertTrue(page.locator("#anNext").is_disabled())
        self.assertEqual(page.locator(".an-row").count(), 4, "nothing was added for the missing consumer")
        page.click("#anStop")
        self.assertTrue(page.locator("#anSimBox").is_hidden())
        self.assertEqual(page.locator(".an-row.sim-at").count(), 0)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
