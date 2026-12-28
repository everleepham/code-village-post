#!/usr/bin/env python3
"""The big picture of a codebase, for /village:explain overview.

A quick look at every repo listed in .code-village/project.json, without a model: which parts it
has (folders and packages grouped into modules), which part imports which, where the programs
start, and which technologies it relies on. The explainer starts from this, so an overview of a
large repo costs a few files read, not the whole repo.

    overview.py scan  <slug>                 writes .code-village/explain/<slug>/overview.json, prints a summary
    overview.py draft <slug> [--per-repo N]  a first map from the scan: one lane per repo, entry points first
    overview.py layout <slug>                lay the map out again after adding or removing parts
    overview.py trim <slug> <node id> ...    remove parts (and their lines) from the map
    overview.py next <slug> --flow "checkout" --why "<one plain sentence>" [--start repo/path:line]
                                             a flow worth explaining next (at most 6)
    overview.py show <slug>

Optional --dir <project root>; default: the nearest folder holding .code-village/.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import explain  # noqa: E402
import map as village_map  # noqa: E402

SKIP_DIRS = {".git", ".hg", "node_modules", "vendor", "dist", "build", "out", "target", ".venv", "venv", "env", "__pycache__",
             ".next", ".nuxt", "coverage", ".code-village", "third_party", ".idea", ".vscode", ".tox", ".mypy_cache", ".pytest_cache",
             "bin", "obj", "site-packages", "dist-packages", ".gradle", "Pods", ".terraform"}
LANGS = {".py": "Python", ".go": "Go", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript", ".jsx": "JavaScript",
         ".mjs": "JavaScript", ".cjs": "JavaScript", ".java": "Java", ".kt": "Kotlin", ".rb": "Ruby", ".rs": "Rust", ".php": "PHP",
         ".cs": "C#", ".swift": "Swift", ".scala": "Scala", ".c": "C", ".h": "C", ".cc": "C++", ".cpp": "C++", ".hpp": "C++",
         ".ex": "Elixir", ".exs": "Elixir", ".dart": "Dart", ".vue": "Vue", ".svelte": "Svelte"}
CONTAINERS = {"src", "internal", "pkg", "cmd", "apps", "packages", "libs", "lib", "services", "modules", "app", "components", "crates"}
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "testdata", "e2e", "fixtures", "mocks", "__mocks__"}
TEST_FILE = re.compile(r"(_test\.go|_test\.py|^test_.*\.py|\.(test|spec)\.[jt]sx?|Test\.java|_spec\.rb)$")
MAX_FILES = 6000          # files looked at per repo; a bigger repo is sampled in path order
MAX_BYTES = 200_000       # bytes read per file
MAX_NEXT = 6
JS_EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")

# what a dependency or an image name says about the technology behind it: (pattern, name, map kind)
KNOWN = [
    (r"(^|[/@-])nats([./-]|$)", "NATS", "queue"), (r"kafka|sarama|confluent", "Kafka", "queue"),
    (r"amqp|rabbitmq|pika$|amqplib", "RabbitMQ", "queue"), (r"celery", "Celery", "queue"), (r"bullmq|(^|/)bull$", "BullMQ", "queue"),
    (r"(^|/)(sqs|sns)|aws-sdk.*/(sqs|sns)", "AWS SQS/SNS", "queue"),
    (r"redis", "Redis", "db"), (r"postgres|pgx|lib/pq|psycopg|asyncpg|^pg$|^pg-", "PostgreSQL", "db"), (r"mysql|mariadb", "MySQL", "db"),
    (r"mongo", "MongoDB", "db"), (r"sqlite", "SQLite", "db"), (r"elasticsearch|opensearch", "Elasticsearch", "db"),
    (r"dynamodb", "DynamoDB", "db"), (r"cassandra|gocql", "Cassandra", "db"), (r"clickhouse", "ClickHouse", "db"),
    (r"stripe", "Stripe", "external"), (r"twilio", "Twilio", "external"), (r"sendgrid", "SendGrid", "external"),
    (r"openai", "OpenAI", "external"), (r"anthropic", "Anthropic API", "external"), (r"boto3|aws-sdk|aws/aws-sdk", "AWS", "external"),
    (r"google-cloud|cloud\.google\.com|@google-cloud", "Google Cloud", "external"), (r"firebase", "Firebase", "external"),
    (r"grpc", "gRPC", "lib"), (r"graphql", "GraphQL", "lib"), (r"sqlalchemy", "SQLAlchemy", "lib"), (r"prisma", "Prisma", "lib"),
    (r"gorm", "GORM", "lib"), (r"typeorm", "TypeORM", "lib"), (r"sequelize", "Sequelize", "lib"), (r"temporal", "Temporal", "lib"),
    (r"^express$", "Express", "lib"), (r"fastify", "Fastify", "lib"), (r"@nestjs", "NestJS", "lib"), (r"^next$", "Next.js", "lib"),
    (r"^react$", "React", "lib"), (r"^vue$", "Vue", "lib"), (r"^svelte", "Svelte", "lib"), (r"^@angular/core$", "Angular", "lib"),
    (r"fastapi", "FastAPI", "lib"), (r"^flask", "Flask", "lib"), (r"^django$|^django[<>=~]", "Django", "lib"),
    (r"gin-gonic", "Gin", "lib"), (r"labstack/echo", "Echo", "lib"), (r"go-chi", "chi", "lib"), (r"gorilla/mux", "gorilla/mux", "lib"),
    (r"gofiber", "Fiber", "lib"), (r"spring-boot", "Spring Boot", "lib"), (r"^rails$", "Rails", "lib"),
]
KNOWN_RE = [(re.compile(p, re.I), n, k) for p, n, k in KNOWN]


class OverviewError(ValueError):
    pass


# --------------------------------------------------------------------------- files
def _read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read(MAX_BYTES)
    except OSError:
        return ""


def _walk(repo_path: str) -> List[str]:
    out = []
    for here, dirs, files in os.walk(repo_path):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        rel = os.path.relpath(here, repo_path)
        for name in sorted(files):
            if os.path.splitext(name)[1].lower() in LANGS:
                out.append(name if rel == "." else os.path.join(rel, name).replace(os.sep, "/"))
                if len(out) >= MAX_FILES:
                    return out
    return out


def is_test(rel: str) -> bool:
    parts = rel.split("/")
    return any(p in TEST_DIRS for p in parts[:-1]) or bool(TEST_FILE.search(parts[-1]))


def module_of(rel: str) -> str:
    """The part a file belongs to: its first folder, or two levels down inside src/, internal/, cmd/…"""
    parts = rel.split("/")[:-1]
    if not parts:
        return "(root)"
    if parts[0] in CONTAINERS and len(parts) > 1:
        if parts[0] == "src" and parts[1] in CONTAINERS and len(parts) > 2:
            return "/".join(parts[:3])
        return "/".join(parts[:2])
    return parts[0]


# --------------------------------------------------------------------------- imports
GO_BLOCK = re.compile(r"^import\s*\((.*?)\)", re.S | re.M)
GO_ONE = re.compile(r'^import\s+(?:[\w.]+\s+)?"([^"]+)"', re.M)
GO_IN_BLOCK = re.compile(r'(?:[\w.]+\s+)?"([^"]+)"')
PY_FROM = re.compile(r"^\s*from\s+(\.*)([\w.]*)\s+import\s+([\w*, ()]+)", re.M)
PY_IMPORT = re.compile(r"^\s*import\s+([\w.]+(?:\s*,\s*[\w.]+)*)", re.M)
JS_SPEC = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)['"]([^'"]+)['"]""")


def _go_module(repo_path: str) -> str:
    m = re.search(r"^module\s+(\S+)", _read_text(os.path.join(repo_path, "go.mod")), re.M)
    return m.group(1) if m else ""


def go_dirs_of(files) -> Dict[str, str]:
    """Each Go package folder and one of its files (not a test), to resolve imports quickly."""
    out: Dict[str, str] = {}
    for f in sorted(files):
        if f.endswith(".go") and not f.endswith("_test.go"):
            out.setdefault(os.path.dirname(f), f)
    return out


def imports_of(rel: str, text: str, files: set, go_mod: str, go_dirs: Optional[Dict[str, str]] = None) -> Tuple[List[str], List[str]]:
    """(files of this repo that `rel` imports, outside packages it imports)."""
    ext = os.path.splitext(rel)[1].lower()
    local, outside = [], []
    if ext == ".go":
        specs = [s for block in GO_BLOCK.findall(text) for s in GO_IN_BLOCK.findall(block)] + GO_ONE.findall(text)
        for spec in specs:
            if go_mod and (spec == go_mod or spec.startswith(go_mod + "/")):
                folder = spec[len(go_mod) + 1:]
                hit = (go_dirs if go_dirs is not None else go_dirs_of(files)).get(folder)
                if hit:
                    local.append(hit)
            elif "." in spec.split("/")[0]:
                outside.append(spec)
    elif ext == ".py":
        here = rel.split("/")[:-1]
        mods = []
        for dots, name, names in PY_FROM.findall(text):
            if dots:
                base = here[:len(here) - (len(dots) - 1)] if len(dots) > 1 else here
                mods.append(("rel", base + (name.split(".") if name else []), names))
            else:
                mods.append(("abs", name.split("."), names))
        for group in PY_IMPORT.findall(text):
            mods += [("abs", m.strip().split("."), "") for m in group.split(",")]
        for how, parts, names in mods:
            hit = None
            first = [n.strip() for n in names.replace("(", " ").replace(")", " ").split(",") if n.strip() and n.strip() != "*"][:1]
            for prefix in ([[]] if how == "rel" else [[], ["src"]]):
                for cut in range(len(parts), 0, -1):
                    stem = "/".join(prefix + parts[:cut])
                    for cand in ([f"{stem}/{first[0]}.py"] if first and cut == len(parts) else []) + [stem + ".py", stem + "/__init__.py"]:
                        if cand in files:
                            hit = cand
                            break
                    if hit:
                        break
                if hit:
                    break
            if hit:
                local.append(hit)
            elif how == "abs" and parts and parts[0]:
                outside.append(parts[0])
    elif ext in JS_EXT or ext in (".vue", ".svelte"):
        for spec in JS_SPEC.findall(text):
            if spec.startswith((".", "@/", "~/")):
                base = ("src/" + spec[2:]) if spec.startswith(("@/", "~/")) else os.path.normpath(os.path.join(os.path.dirname(rel), spec)).replace(os.sep, "/")
                for cand in [base] + [base + e for e in JS_EXT] + [base + "/index" + e for e in JS_EXT]:
                    if cand in files:
                        local.append(cand)
                        break
            else:
                outside.append("/".join(spec.split("/")[:2]) if spec.startswith("@") else spec.split("/")[0])
    return local, outside


# --------------------------------------------------------------------------- entry points and routes
ROUTE_RE = re.compile(r"""HandleFunc\(\s*"|\b\w+\.(?:get|post|put|delete|patch|Get|Post|Put|Delete|Patch|GET|POST|PUT|DELETE|PATCH)\(\s*['"]/"""
                      r"""|@\w+\.(?:get|post|put|delete|patch|route)\(\s*['"]/|\bpath\(\s*['"]""")
WEB_RE = re.compile(r"\b(FastAPI|Flask|express|fastify|createServer|ListenAndServe|gin\.(?:Default|New)|echo\.New|NestFactory)\s*\(")


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def entries_of(rel: str, text: str) -> List[dict]:
    out = []
    ext = os.path.splitext(rel)[1].lower()
    if ext == ".go" and re.search(r"^package main\b", text, re.M):
        m = re.search(r"^func main\(\)", text, re.M)
        if m:
            out.append({"path": rel, "line": _line_of(text, m.start()), "kind": "program"})
    if ext == ".py":
        m = re.search(r"""^if __name__ == ['"]__main__['"]""", text, re.M)
        if m:
            out.append({"path": rel, "line": _line_of(text, m.start()), "kind": "program"})
    web = WEB_RE.search(text)
    if web and not any(e["path"] == rel for e in out):
        out.append({"path": rel, "line": _line_of(text, web.start()), "kind": "web server"})
    return out


def _package_json(repo_path: str) -> dict:
    try:
        return json.loads(_read_text(os.path.join(repo_path, "package.json")) or "{}")
    except ValueError:
        return {}


# --------------------------------------------------------------------------- technologies
def _deps(repo_path: str) -> List[Tuple[str, str, int]]:
    """(dependency or image name, file, line) from the manifests at the top of a repo."""
    out = []
    text = _read_text(os.path.join(repo_path, "go.mod"))
    for m in re.finditer(r"^\s*(?:require\s+)?([a-z0-9.-]+\.[a-z]{2,}/\S+)\s+v\S+", text, re.M):
        out.append((m.group(1), "go.mod", _line_of(text, m.start())))
    pkg_text = _read_text(os.path.join(repo_path, "package.json"))
    pkg = _package_json(repo_path)
    for section in ("dependencies", "peerDependencies"):
        for name in (pkg.get(section) or {}):
            pos = pkg_text.find(f'"{name}"')
            out.append((name, "package.json", _line_of(pkg_text, pos) if pos >= 0 else 1))
    for name in sorted(os.listdir(repo_path)) if os.path.isdir(repo_path) else []:
        if re.fullmatch(r"requirements.*\.txt", name):
            text = _read_text(os.path.join(repo_path, name))
            for i, line in enumerate(text.splitlines(), 1):
                m = re.match(r"\s*([A-Za-z0-9_.\-\[\]]+)", line)
                if m and not line.lstrip().startswith(("#", "-")):
                    out.append((m.group(1).split("[")[0].lower(), name, i))
        elif name == "pyproject.toml":
            text = _read_text(os.path.join(repo_path, name))
            for i, line in enumerate(text.splitlines(), 1):
                m = re.match(r'\s*"([A-Za-z0-9_.\-]+)', line) or re.match(r"\s*([A-Za-z0-9_.\-]+)\s*=\s*[\"{^~]", line)
                if m and m.group(1).lower() not in ("python", "name", "version", "description", "readme", "requires-python"):
                    out.append((m.group(1).lower(), name, i))
        elif re.fullmatch(r"(docker-)?compose.*\.ya?ml", name):
            text = _read_text(os.path.join(repo_path, name))
            for m in re.finditer(r"^\s*image:\s*['\"]?([\w./-]+)", text, re.M):
                out.append((m.group(1).split("/")[-1], name, _line_of(text, m.start())))
    return out


def technology(name: str) -> Optional[Tuple[str, str]]:
    for rx, tech, kind in KNOWN_RE:
        if rx.search(name):
            return tech, kind
    return None


# --------------------------------------------------------------------------- scan
def _splitter(files: List[str]):
    """A part that holds most of a repo's code (a Python package `app/`, a single `src/`) is split
    one level down, into its sub-folders and files, so the map has more than one box."""
    code = [f for f in files if not is_test(f)]
    counts = Counter(module_of(f) for f in code)
    split = {k for k, c in counts.items() if k != "(root)" and c >= 3 and c > 0.6 * len(code)}

    def key_of(rel: str) -> str:
        k = module_of(rel)
        if k not in split:
            return k
        rest = rel[len(k) + 1:].split("/")
        sub = rest[0] if len(rest) > 1 else os.path.splitext(rest[0])[0]
        return k if sub in ("__init__", "index") else f"{k}/{sub}"
    return key_of


def scan_repo(name: str, repo_path: str) -> dict:
    files = _walk(repo_path)
    fileset = set(files)
    key_of = _splitter(files)
    go_mod = _go_module(repo_path)
    go_dirs = go_dirs_of(files)
    modules: Dict[str, dict] = {}
    edges: Counter = Counter()
    uses: Dict[str, Counter] = defaultdict(Counter)
    langs: Counter = Counter()
    entries: List[dict] = []
    for rel in files:
        langs[LANGS[os.path.splitext(rel)[1].lower()]] += 1
        text = _read_text(os.path.join(repo_path, rel))
        test = is_test(rel)
        key = "(tests)" if test else key_of(rel)
        mod = modules.setdefault(key, {"key": key, "files": 0, "lines": 0, "routes": 0, "tests": test, "biggest": [], "langs": Counter()})
        lines = text.count("\n") + 1
        mod["files"] += 1
        mod["lines"] += lines
        mod["langs"][LANGS[os.path.splitext(rel)[1].lower()]] += 1
        mod["biggest"].append((lines, rel))
        if test:
            continue
        mod["routes"] += len(ROUTE_RE.findall(text))
        entries += entries_of(rel, text)
        local, outside = imports_of(rel, text, fileset, go_mod, go_dirs)
        for target in set(local):
            if not is_test(target) and key_of(target) != key:
                edges[(key, key_of(target))] += 1
        for pkg in set(outside):
            uses[key][pkg] += 1
    pkg = _package_json(repo_path)
    for field in ("main", "module"):
        if isinstance(pkg.get(field), str) and pkg[field].lstrip("./") in fileset:
            entries.append({"path": pkg[field].lstrip("./"), "line": 1, "kind": "package main"})
    bins = pkg.get("bin")
    for target in (bins.values() if isinstance(bins, dict) else [bins] if isinstance(bins, str) else []):
        if isinstance(target, str) and target.lstrip("./") in fileset:
            entries.append({"path": target.lstrip("./"), "line": 1, "kind": "command"})
    tech: Dict[str, dict] = {}
    for dep, where, line in _deps(repo_path):
        found = technology(dep)
        if found:
            t = tech.setdefault(found[0], {"name": found[0], "kind": found[1], "evidence": f"{name}/{where}:{line}", "modules": []})
            if where.startswith(("docker-compose", "compose")):
                t["runs_locally"] = True
    for key, counter in uses.items():
        for dep in counter:
            found = technology(dep)
            if found:
                t = tech.setdefault(found[0], {"name": found[0], "kind": found[1], "evidence": "", "modules": []})
                if key not in t["modules"]:
                    t["modules"].append(key)
    seen, uniq = set(), []
    for e in entries:
        if e["path"] not in seen:
            seen.add(e["path"])
            uniq.append(e)
    out_modules = []
    for key, m in sorted(modules.items(), key=lambda kv: -kv[1]["files"]):
        out_modules.append({"key": key, "files": m["files"], "lines": m["lines"], "routes": m["routes"], "tests": m["tests"],
                            "language": m["langs"].most_common(1)[0][0] if m["langs"] else "",
                            "biggest": [r for _, r in sorted(m["biggest"], reverse=True)[:3]],
                            "entries": [e["path"] for e in uniq if key_of(e["path"]) == key]})
    return {"name": name, "files": len(files), "sampled": len(files) >= MAX_FILES, "languages": dict(langs.most_common()),
            "modules": out_modules, "edges": [{"from": a, "to": b, "imports": n} for (a, b), n in edges.most_common()],
            "entries": uniq[:30], "tech": sorted(tech.values(), key=lambda t: ({"queue": 0, "db": 1, "external": 2, "lib": 3}[t["kind"]], t["name"]))}


def _path(root: str, slug: str) -> str:
    return os.path.join(explain.folder(root, slug), "overview.json")


def _load(root: str, slug: str) -> dict:
    data = explain._read(_path(root, slug), None)
    if not data:
        raise OverviewError(f"no overview for '{slug}' yet: run overview.py scan {slug}")
    return data


def scan(root: str, slug: str) -> str:
    os.makedirs(explain.folder(root, slug), exist_ok=True)
    old = explain._read(_path(root, slug), {}) or {}
    repos = []
    for repo in explain._repos(root):
        path = explain._repo_path(root, repo)
        if not os.path.isdir(path):
            raise OverviewError(f"repo {repo.get('name')}: folder {path} not found (fix its path in .code-village/project.json)")
        repos.append(scan_repo(repo.get("name") or os.path.basename(path), path))
    data = {"repos": repos, "next": old.get("next", [])}
    explain._write(_path(root, slug), data)
    return summary(data)


def summary(data: dict) -> str:
    lines = []
    for r in data["repos"]:
        langs = ", ".join(f"{k} {v}" for k, v in list(r["languages"].items())[:4]) or "no code files"
        lines.append(f"{r['name']}: {r['files']} code files ({langs}){' (sampled)' if r['sampled'] else ''}")
        for m in [m for m in r["modules"] if not m["tests"]][:15]:
            extra = []
            if m["entries"]:
                extra.append("starts: " + ", ".join(m["entries"][:2]))
            if m["routes"]:
                extra.append(f"{m['routes']} routes")
            lines.append(f"  {m['key']}: {m['files']} files, {m['lines']} lines{' · ' + ' · '.join(extra) if extra else ''}")
        tests = next((m for m in r["modules"] if m["tests"]), None)
        if tests:
            lines.append(f"  tests: {tests['files']} files")
        if r["edges"]:
            lines.append("  imports: " + ", ".join(f"{e['from']}→{e['to']}" for e in r["edges"][:12]))
        if r["tech"]:
            lines.append("  uses: " + ", ".join(t["name"] + (f" ({', '.join(t['modules'][:3])})" if t["modules"] else "") for t in r["tech"]))
    if data.get("next"):
        lines.append("explain next: " + "; ".join(n["flow"] for n in data["next"]))
    return "\n".join(lines)


# --------------------------------------------------------------------------- the first map
def _node_id(repo_index: int, key: str, many: bool, taken: set) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", key.lower().replace("(root)", "root")).strip("-") or "root"
    nid = (f"r{repo_index + 1}-{base}" if many else base)[:40].strip("-")
    n, out = 2, nid
    while out in taken:
        out = f"{nid[:36]}-{n}"
        n += 1
    taken.add(out)
    return out


def _label(key: str) -> str:
    parts = key.split("/")
    last = parts[-1] if key != "(root)" else "top level"
    text = f"{last} program" if len(parts) > 1 and parts[-2] == "cmd" else last
    text = re.sub(r"[_-]+", " ", text)
    words = text.split()[:3]
    return " ".join(words)[:24] or "part"


def draft(root: str, slug: str, per_repo: int = 0) -> str:
    data = _load(root, slug)
    repos = data["repos"]
    many = len(repos) > 1
    per_repo = per_repo or max(6, min(12, 36 // max(1, len(repos))))
    nodes, edges, taken = [], [], set()
    ids: Dict[Tuple[str, str], str] = {}
    for i, r in enumerate(repos):
        incoming = Counter(e["to"] for e in r["edges"])
        code = [m for m in r["modules"] if not m["tests"] and (m["lines"] >= 3 or m["entries"])]  # an empty __init__.py is not a part
        score = lambda m: m["files"] + 6 * bool(m["entries"]) + 2 * min(m["routes"], 5) + 2 * incoming[m["key"]]
        keep = sorted(code, key=score, reverse=True)[:per_repo]
        keep += [m for m in code if m["entries"] and m not in keep][:3]
        for m in keep:
            nid = _node_id(i, m["key"], many, taken)
            ids[(r["name"], m["key"])] = nid
            bits = [f"{m['files']} {m['language'] or 'code'} files"]
            if m["entries"]:
                bits.append("a program starts here")
            elif m["routes"]:
                bits.append(f"{m['routes']} routes")
            files = (m["entries"] + [f for f in m["biggest"] if f not in m["entries"]])[:3]
            nodes.append({"id": nid, "label": _label(m["key"]), "kind": "api" if m["routes"] else "module", "repo": r["name"], "files": files,
                          "why": village_map.check_label(", ".join(bits), 12, 90, "why"), "changed_by": [], "planned": False,
                          # entry points are where to start reading: drawn in the explained colour
                          "added_by": slug if m["entries"] else None, "module": m["key"]})
        for e in r["edges"]:
            a, b = ids.get((r["name"], e["from"])), ids.get((r["name"], e["to"]))
            if a and b:
                edges.append({"from": a, "to": b, "label": None, "planned": False, "added_by": None})
    tech_ids: Dict[str, str] = {}
    for i, r in enumerate(repos):
        for t in r["tech"]:
            if t["kind"] == "lib" or not (t["modules"] or t.get("runs_locally")):
                continue
            if t["name"] not in tech_ids:
                nid = _node_id(0, "x-" + t["name"], False, taken)
                tech_ids[t["name"]] = nid
                nodes.append({"id": nid, "label": village_map.check_label(t["name"][:24], 3, 24, "label") if len(t["name"].split()) <= 3 else t["name"].split()[0],
                              "kind": t["kind"], "files": [], "changed_by": [], "planned": False, "added_by": None,
                              "why": village_map.check_label(f"{t['name']}, outside the code", 12, 90, "why")})
            for key in t["modules"]:
                a = ids.get((r["name"], key))
                if a and not any(e["from"] == a and e["to"] == tech_ids[t["name"]] for e in edges):
                    edges.append({"from": a, "to": tech_ids[t["name"]], "label": None, "planned": False, "added_by": None})
    if len(nodes) > village_map.MAX_NODES:
        raise OverviewError("too many parts for one map: draft again with a smaller --per-repo")
    the_map = {"version": 1, "tasks": [{"id": slug, "started": ""}], "current_task": slug, "nodes": nodes, "edges": edges}
    lay_out(the_map)
    village_map.validate(the_map)
    explain._write(os.path.join(explain.folder(root, slug), "map.json"), the_map)
    starts = sum(1 for n in nodes if n.get("added_by"))
    return (f"first map: {len(nodes)} parts ({starts} where a program starts), {len(edges)} lines, {len(repos)} lane(s). "
            "Rename parts with plain labels (map.py node <id> --label …), trim the noise (overview.py trim), then overview.py layout.")


def lay_out(the_map: dict) -> int:
    """One lane per repo (and one for what is outside the code). In each lane, columns follow the
    imports: where a program starts on the left, what it uses to the right."""
    nodes, edges = the_map["nodes"], the_map["edges"]
    repos: List[str] = []
    for n in nodes:
        r = n.get("repo") or ""
        if r and r not in repos:
            repos.append(r)
    if any(not n.get("repo") for n in nodes):
        repos.insert((len(repos) + 1) // 2, "")
    by_id = {n["id"]: n for n in nodes}
    out_edges: Dict[str, List[str]] = defaultdict(list)
    for e in edges:
        if e["from"] in by_id and e["to"] in by_id:
            out_edges[e["from"]].append(e["to"])
    col: Dict[str, int] = {}
    for r in [x for x in repos if x]:
        members = [n["id"] for n in nodes if (n.get("repo") or "") == r]
        starts = [m for m in members if by_id[m].get("added_by")] or [m for m in members if not any(m in out_edges[x] for x in members)] or members[:1]
        depth = {s: 0 for s in starts}
        for _ in range(len(members)):  # longest import path from a start, so what is used sits right of what uses it
            moved = False
            for a in list(depth):
                for b in out_edges[a]:
                    if b in members and b not in starts and depth.get(b, -1) < depth[a] + 1 <= len(members):
                        depth[b] = depth[a] + 1
                        moved = True
            if not moved:
                break
        lone = [m for m in members if m not in depth]
        for m in members:
            col[m] = depth.get(m, (max(depth.values()) + 1) if depth else 0)
        # a column of more than 4 parts spills to the right, so lanes stay low
        counts: Counter = Counter()
        for m in sorted(members, key=lambda x: (col[x], x in lone, -len(out_edges[x]))):
            while counts[col[m]] >= 4:
                col[m] += 1
            counts[col[m]] += 1
    # outside the code: one row, each part right of the parts that use it
    last = -1
    outside = [n for n in nodes if not n.get("repo")]
    for n in outside:
        users = [col[e["from"]] for e in edges if e["to"] == n["id"] and e["from"] in col] + \
                [col[e["to"]] for e in edges if e["from"] == n["id"] and e["to"] in col]
        n["_want"] = (sorted(users)[len(users) // 2] + 1) if users else 0
    for n in sorted(outside, key=lambda x: (x["_want"], x["id"])):
        col[n["id"]] = max(n.pop("_want"), last + 1)
        last = col[n["id"]]
    lanes, top = [], 40
    row_of: Dict[str, int] = {}
    for r in repos:
        members = [n for n in nodes if (n.get("repo") or "") == r]
        rows: Counter = Counter()
        for c in sorted({col[n["id"]] for n in members}):
            here = [n for n in members if col[n["id"]] == c]
            def pull(n):  # sit near the parts it is joined to, so fewer lines cross
                near = [row_of[e["from"]] for e in edges if e["to"] == n["id"] and e["from"] in row_of] + \
                       [row_of[e["to"]] for e in edges if e["from"] == n["id"] and e["to"] in row_of]
                return (sum(near) / len(near)) if near else 99
            for n in sorted(here, key=lambda x: (pull(x), x["id"])):
                row = rows[c]
                rows[c] += 1
                row_of[n["id"]] = row
                n["x"], n["y"] = 160 + c * village_map.LANE_COL, top + 75 + row * 90
        h = max(village_map.LANE_MAIN, 60 + max(rows.values() or [1]) * 90)
        lanes.append({"repo": r, "label": r or "outside the code", "y": top, "h": h})
        top += h + 16
    the_map["lanes"] = lanes
    return len(nodes)


def layout(root: str, slug: str) -> str:
    path = os.path.join(explain.folder(root, slug), "map.json")
    the_map = village_map.load(path)
    n = lay_out(the_map)
    village_map.save(path, the_map)
    return f"placed {n} part(s) in {len(the_map['lanes'])} lane(s)"


def trim(root: str, slug: str, node_ids: List[str]) -> str:
    path = os.path.join(explain.folder(root, slug), "map.json")
    the_map = village_map.load(path)
    missing = [i for i in node_ids if not village_map.node_by_id(the_map, i)]
    if missing:
        raise OverviewError(f"no part {', '.join(missing)} on the map")
    the_map["nodes"] = [n for n in the_map["nodes"] if n["id"] not in node_ids]
    the_map["edges"] = [e for e in the_map["edges"] if e["from"] not in node_ids and e["to"] not in node_ids]
    lay_out(the_map)
    village_map.save(path, the_map)
    return f"removed {len(node_ids)} part(s); {len(the_map['nodes'])} left"


def suggest(root: str, slug: str, flow: str, why: str, start: str = "") -> str:
    data = _load(root, slug)
    flow = explain._limit("topic", flow.strip())
    why = explain._limit("plain", " ".join(why.split()))
    if not flow or not why:
        raise OverviewError("give the flow a short name and say in one sentence why it is worth explaining")
    if start and not re.fullmatch(r"[\w.-]+/[^\s:]+:\d+", start):
        raise OverviewError("--start is repo/path:line, for example shop-api/src/checkout.ts:12")
    nxt = [n for n in data.get("next", []) if n["flow"].lower() != flow.lower()]
    if len(nxt) >= MAX_NEXT:
        raise OverviewError(f"at most {MAX_NEXT} flows to explain next: keep the ones a newcomer needs first")
    nxt.append({"flow": flow, "why": why, "start": start, "command": f"/village:explain the {flow} flow"})
    data["next"] = nxt
    explain._write(_path(root, slug), data)
    return f"explain next: {len(nxt)} flow(s)"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="The big picture of a codebase, for /village:explain overview.")
    p.add_argument("--dir", help="project root (default: the nearest folder holding .code-village/)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan").add_argument("slug")
    s = sub.add_parser("draft"); s.add_argument("slug"); s.add_argument("--per-repo", type=int, default=0)
    sub.add_parser("layout").add_argument("slug")
    s = sub.add_parser("trim"); s.add_argument("slug"); s.add_argument("ids", nargs="+")
    s = sub.add_parser("next"); s.add_argument("slug"); s.add_argument("--flow", required=True); s.add_argument("--why", required=True)
    s.add_argument("--start", default="")
    sub.add_parser("show").add_argument("slug")
    a = p.parse_args(argv)
    try:
        root = explain.find_root(a.dir)
        if a.cmd == "scan":
            print(scan(root, a.slug))
        elif a.cmd == "draft":
            print(draft(root, a.slug, a.per_repo))
        elif a.cmd == "layout":
            print(layout(root, a.slug))
        elif a.cmd == "trim":
            print(trim(root, a.slug, a.ids))
        elif a.cmd == "next":
            print(suggest(root, a.slug, a.flow, a.why, a.start))
        else:
            print(summary(_load(root, a.slug)))
        return 0
    except (OverviewError, explain.ExplainError, village_map.MapError) as exc:
        print(f"overview: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
