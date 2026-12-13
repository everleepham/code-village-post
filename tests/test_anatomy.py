"""Tests for tools/anatomy.py: symbols from real code, and the links between them."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import anatomy  # noqa: E402

GO = {
    "store/store.go": '''package store

// Store keeps stock counts. "{" in a comment must not count.
type Store interface {
	Decrement(ctx context.Context, items []Item) error
	Get(ctx context.Context, sku string) (int, error)
}

type Item struct {
	SKU string
	Qty int
}
''',
    "store/postgres.go": '''package store

type PgStore struct{ db *sql.DB }

func (p *PgStore) Decrement(ctx context.Context, items []Item) error { return nil }
''',
    "store/get.go": '''package store

func (p *PgStore) Get(ctx context.Context, sku string) (int, error) {
	return 0, nil
}
''',
    "consumer/worker.go": '''package consumer

type Worker struct {
	store store.Store
	byID  map[string]*store.Item
}

func NewWorker(s store.Store) *Worker {
	return &Worker{store: s}
}

func (w *Worker) handle(msg []byte) (res struct{ ok bool }, err error) {
	return res, w.Reserve(context.Background(), decode(msg))
}

func (w *Worker) Reserve(ctx context.Context, items []store.Item) error {
	if err := w.store.Decrement(ctx, items); err != nil {
		return fmt.Errorf("reserve: %w {", err)
	}
	return nil
}

func decode(b []byte) []store.Item { return nil }
''',
}
PY = '''from typing import Protocol


class Store(Protocol):
    def decrement(self, items: list) -> None: ...


class PgStore:
    def decrement(self, items: list) -> None:
        self.db.execute("UPDATE stock SET qty = qty - 1")


class Reserver:
    store: Store

    def reserve(self, items: list) -> None:
        self.store.decrement(items)
        notify(items)


def notify(items):
    print("reserved", len(items))
'''
TS = '''export interface Publisher {
  publish(subject: string, data: Uint8Array): Promise<void>;
}

export class JetStreamPublisher implements Publisher {
  async publish(subject: string, data: Uint8Array): Promise<void> {
    await this.js.publish(subject, data);
  }
}

export class DeadLetterQueue {
  private publisher: Publisher;
  constructor(publisher: Publisher) {
    this.publisher = publisher;
  }

  async park(msg: Msg, reason: string): Promise<void> {
    const headers = buildHeaders(reason); // "{ not a brace"
    await this.publisher.publish(`${msg.subject}.dlq`, msg.data);
  }
}

export const buildHeaders = (reason: string) => ({ reason });

export function shouldPark(tries: number): boolean {
  return tries >= 5;
}
'''


class ParserTests(unittest.TestCase):
    def test_go(self):
        syms = {s["name"]: s for s in anatomy.parse_go(GO["consumer/worker.go"])}
        self.assertEqual(syms["Worker.handle"]["kind"], "method")
        self.assertEqual((syms["Worker.handle"]["line"], syms["Worker.handle"]["end"]), (12, 14), "a struct{} in the results is not the body")
        self.assertEqual((syms["Worker.Reserve"]["line"], syms["Worker.Reserve"]["end"]), (16, 21), "braces inside strings do not count")
        self.assertIn("Decrement", syms["Worker.Reserve"]["calls"])
        self.assertEqual(syms["Worker"]["types"], ["Item", "Store"], "package-qualified field types count")
        store = {s["name"]: s for s in anatomy.parse_go(GO["store/store.go"])}
        self.assertEqual((store["Store"]["kind"], store["Store"]["methods"]), ("interface", ["Decrement", "Get"]))
        self.assertEqual(store["Item"]["kind"], "struct")

    def test_python(self):
        syms = {s["name"]: s for s in anatomy.parse_python(PY)}
        self.assertEqual(syms["Store"]["kind"], "interface")
        self.assertTrue(syms["Store"]["structural"])
        self.assertEqual(syms["Reserver"]["types"], ["Store"])
        self.assertEqual(syms["Reserver.reserve"]["calls"], ["decrement", "notify"])
        self.assertEqual((syms["notify"]["line"], syms["notify"]["end"]), (21, 22))

    def test_typescript(self):
        syms = {s["name"]: s for s in anatomy.parse_ts(TS)}
        self.assertEqual(syms["Publisher"]["methods"], ["publish"])
        self.assertEqual(syms["JetStreamPublisher"]["implements"], ["Publisher"])
        self.assertEqual((syms["DeadLetterQueue.park"]["line"], syms["DeadLetterQueue.park"]["end"]), (17, 20))
        self.assertEqual(syms["DeadLetterQueue.park"]["calls"], ["buildHeaders", "publish"])
        self.assertIn("Publisher", syms["DeadLetterQueue"]["types"])
        self.assertEqual(syms["buildHeaders"]["kind"], "func")
        self.assertEqual(syms["shouldPark"]["end"], 27)


class ToolTests(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cvp-anat-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        for rel, text in {**GO, "py/stock.py": PY, "ts/dlq.ts": TS, "rust/lib.rs": "pub fn reserve(items: &[Item]) {}\n"}.items():
            os.makedirs(os.path.dirname(os.path.join(self.root, rel)), exist_ok=True)
            with open(os.path.join(self.root, rel), "w") as f:
                f.write(text)
        os.makedirs(os.path.join(self.root, ".code-village"))
        with open(os.path.join(self.root, ".code-village", "project.json"), "w") as f:
            json.dump({"project": "p", "repos": [{"name": "p", "path": ".", "access": "read"}]}, f)

    def run_tool(self, *args, anatomy_file=None):
        extra = ["--anatomy", anatomy_file] if anatomy_file else []
        return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "anatomy.py"), "--dir", self.root, *extra, *args],
                              capture_output=True, text=True)

    def edges(self):
        with open(os.path.join(self.root, ".code-village", "anatomy.json")) as f:
            data = json.load(f)
        return {(e["from"].split(":")[-1], e["kind"], e["to"].split(":")[-1]) for e in data["edges"]}

    def test_scan_lists_symbols_with_lines(self):
        out = self.run_tool("scan", "store", "consumer").stdout
        self.assertIn("interface Store", out)
        self.assertIn("methods: Decrement, Get", out)
        self.assertIn("method    Worker.Reserve", out)
        self.assertIn("16-21", out)

    def test_go_calls_go_through_the_interface_the_struct_holds(self):
        out = self.run_tool("add", "consumer/worker.go:Worker", "consumer/worker.go:Worker.handle", "consumer/worker.go:Worker.Reserve",
                            "store/store.go:Store", "store/postgres.go:PgStore", "store/postgres.go:PgStore.Decrement")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.run_tool("auto")
        edges = self.edges()
        self.assertIn(("Worker.Reserve", "calls", "Store"), edges)
        self.assertNotIn(("Worker.Reserve", "calls", "PgStore.Decrement"), edges)
        self.assertIn(("Worker.handle", "calls", "Worker.Reserve"), edges)
        self.assertIn(("PgStore", "implements", "Store"), edges, "Get lives in another file of the package")
        self.assertIn(("Worker", "uses", "Store"), edges)

    def test_python_and_typescript_links(self):
        self.run_tool("add", "py/stock.py:Store", "py/stock.py:PgStore", "py/stock.py:Reserver", "py/stock.py:Reserver.reserve", "py/stock.py:notify",
                      "ts/dlq.ts:Publisher", "ts/dlq.ts:JetStreamPublisher", "ts/dlq.ts:DeadLetterQueue", "ts/dlq.ts:DeadLetterQueue.park", "ts/dlq.ts:buildHeaders")
        self.run_tool("auto")
        edges = self.edges()
        for e in [("PgStore", "implements", "Store"), ("Reserver.reserve", "calls", "Store"), ("Reserver.reserve", "calls", "notify"),
                  ("JetStreamPublisher", "implements", "Publisher"), ("DeadLetterQueue.park", "calls", "Publisher"), ("DeadLetterQueue.park", "calls", "buildHeaders")]:
            self.assertIn(e, edges)
        with open(os.path.join(self.root, ".code-village", "anatomy.json")) as f:
            call = next(e for e in json.load(f)["edges"] if e["from"].endswith("DeadLetterQueue.park") and e["to"].endswith("Publisher"))
        self.assertEqual((call["label"], call["line"]), ("publish()", 19))

    def test_only_real_symbols_and_links(self):
        self.assertIn("Nope is not defined in consumer/worker.go", self.run_tool("add", "consumer/worker.go:Nope").stderr)
        self.assertIn("did you mean: Worker.Reserve", self.run_tool("add", "consumer/worker.go:reserve").stderr)
        self.assertIn("outside the repo", self.run_tool("add", "../etc/passwd:root").stderr)
        self.run_tool("add", "consumer/worker.go:decode", "store/store.go:Store")
        out = self.run_tool("link", "consumer/worker.go:decode", "store/store.go:Store", "--kind", "calls")
        self.assertIn("decode does not call Store", out.stderr)
        self.assertEqual(self.run_tool("link", "consumer/worker.go:decode", "store/store.go:Store", "--kind", "calls", "--force", "--line", "23").returncode, 0)
        self.assertIn("not an interface", self.run_tool("link", "store/store.go:Store", "consumer/worker.go:decode", "--kind", "implements").stderr)
        self.assertIn("no parser for .rs", self.run_tool("add", "rust/lib.rs:reserve").stderr)
        self.assertEqual(self.run_tool("add", "rust/lib.rs:reserve", "--line", "1", "--kind", "func").returncode, 0)
        self.assertIn("does not mention", self.run_tool("add", "rust/lib.rs:other", "--line", "1", "--kind", "func").stderr)

    def test_validate_notices_code_that_moved(self):
        self.run_tool("add", "consumer/worker.go:decode")
        self.assertEqual(self.run_tool("validate").stdout.strip(), "OK")
        path = os.path.join(self.root, "consumer", "worker.go")
        with open(path) as f:
            text = f.read()
        with open(path, "w") as f:
            f.write("// moved\n" * 5 + text)
        self.assertIn("no longer defines decode", self.run_tool("validate").stdout)
        self.run_tool("add", "consumer/worker.go:decode")
        self.assertEqual(self.run_tool("validate").stdout.strip(), "OK", "adding it again refreshes the line")

    def test_explained_commits_mark_new_and_changed_symbols(self):
        git = lambda *a, who="Bob": subprocess.run(["git", "-C", self.root, "-c", f"user.name={who}", "-c", "user.email=x@y", *a], check=True, capture_output=True)
        git("init", "-q", "-b", "main"); git("add", "-A"); git("commit", "-qm", "base")
        path = os.path.join(self.root, "consumer", "worker.go")
        with open(path) as f:
            text = f.read()
        text = text.replace("\treturn nil\n}\n\nfunc decode", "\tlog(items)\n\treturn nil\n}\n\nfunc decode")
        text += "\nfunc backoff(n int) int {\n\treturn n * n\n}\n"
        with open(path, "w") as f:
            f.write(text)
        git("commit", "-qam", "feat: backoff", who="Alice")
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "explain.py"), "--dir", self.root, "start", "a", "--request", "x"], check=True, capture_output=True)
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "explain.py"), "--dir", self.root, "select", "a", "--author", "Alice"], check=True, capture_output=True)
        out = self.run_tool("add", "consumer/worker.go:Worker.Reserve", "consumer/worker.go:backoff", "consumer/worker.go:decode",
                            anatomy_file=".code-village/explain/a/anatomy.json").stdout
        self.assertIn("Worker.Reserve [changed]", out)
        self.assertIn("backoff [new]", out)
        self.assertNotIn("decode [", out)


if __name__ == "__main__":
    unittest.main()
