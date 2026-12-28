# Changelog

Village follows [Semantic Versioning](https://semver.org/). Before 1.0, a minor version can change what Village does.

## 0.14.0 — 2026-12-28

### Added
- **The big picture.** `/village:explain the big picture` (or `overview`, `the whole repo`, `where do I start`) explains the whole codebase at once: one map with a lane per repo and one for what is outside the code, where each program starts in teal on the left, plain names for every part, how the repos talk, which files to open first, and 3 to 6 flows worth explaining next.
- `tools/overview.py`: a scanner that looks at every listed repo without a model (parts, imports between them, entry points, routes, technologies from manifests, compose files and imports) and drafts the map, so an overview of a large repo reads a few dozen files, not all of them.
- **Explain next** on the dashboard: the big picture's flows, each with its `/village:explain the … flow` command and a **Copy** button. The big picture is listed first in its project, and has no Anatomy button (explain a flow for that).
- The Next card and the start-of-session line suggest the big picture until one exists.

### Changed
- Mermaid diagrams in the chat use the dashboard's colours (teal for the explained part).

## 0.13.0 — 2026-12-27

Village now does one thing: it helps you understand code. *It takes a village to understand a codebase.*

### Removed
- **Writing code.** `/village:start`, `/village:mode`, `/village:status`, `/village:stop` and `/village:lessons` are gone, with the context, planner, coder, tester, reviewer and evaluator agents, the letters and their gates, light mode, lessons and the quality checks. The last version that writes code is tagged `v0.12.2`.
- The MCP server (`.mcp.json`). The dashboard link now comes from `tools/dashboard.py`.
- The snow globes and the paper post office, and the 3D library they needed.
- The guard's write-repo, scope and git rules for code-writing tasks. It keeps one rule: a session that is explaining changes nothing.

### Changed
- **The dashboard opens on your explanations**: one card per project, its explanations newest first. Click one to open its map, then **Anatomy** and **▶ Simulate**; **← All explanations** goes back.
- `/village:init` asks only for the other repos a flow may go through (all read-only) and the explanation language.
- `/village:ask` answers from the code and your explanations, citing `repo/path:line`.
- Every new session's reminder and the Next card only point to `/village:explain`, `/village:ask` and `/village:dashboard`.
- The documentation and the website were rewritten for explaining only.

### Upgrading
- Projects set up by earlier versions keep working: unknown keys in `project.json` are ignored, and the records of old tasks are left alone.
- The hub of an earlier version is replaced on the first Village command, unless it still has a letter waiting.

## 0.12.2 — 2026-12-14

### Added
- `/village:explain simulate [slug]` adds the anatomy and a simulation to an explanation made before they existed, without redoing it (the newest explanation when no slug is given).

### Fixed
- The **Simulate** button was simply missing on explanations without a simulation, with no word why. The **Anatomy** button now always shows in the explain view, and when something is missing it says so with the command to type.

## 0.12.1 — 2026-12-14

### Fixed
- **"PreToolUse:Bash hook failed".** A Claude Code session opened before a plugin update still pointed to the old version; once it was gone, starting the guard failed on every command, and on machines with a `python` command it exited with code 2, which made Claude Code block the command. Now the hook says "restart Claude Code" instead. Without Python it says Python 3.10+ is needed. It never exits with an error.
- The guard reads the hook event as UTF-8 whatever the terminal's encoding, and nothing it meets can make it exit with an error.

## 0.12.0 — 2026-12-13

### Added
- **Simulate** on the anatomy: press **▶ Simulate** to watch one real case run through the code, step by step. Each step lights up the part that acts, a token carrying what travels moves to the next part, a caption says what happens, and the code on the left jumps to that line. Step back, pause, step forward, play again.
- Things outside the code (a NATS server, a stream, a subject, a table, an API) can join the anatomy, each only with the line of code that uses it.
- `anatomy.py service`, `run` and `step` record them; every step is checked against the code (a call must be a real call, a line must be inside its function, a message names what it passes through). A part the code does not have is refused: the run ends with a stop step that says what is missing.

### Fixed
- An explanation of a folder (not of someone's commits) no longer marks every symbol as new.

## 0.11.0 — 2026-12-13

### Added
- **The anatomy**: an **Anatomy** button above the code map opens the parts up into their functions, methods, interfaces, structs and classes, one card per file, with arrows for who calls whom (through which interface method), which struct implements which interface, and which type uses which. Hover a symbol to follow its links; click it to read its code at that line. Symbols added or changed by the task, or by the commits being explained, are marked.
- `tools/anatomy.py` reads the symbols from the code itself (Python with its own parser; Go and TypeScript/JavaScript by careful text parsing; other languages by file and line), finds call, implements, embeds and uses links between the ones an agent picks, and refuses symbols or calls that are not in the code.
- `/village:explain` always draws an anatomy; in Write code + explain, the explainer draws one for what the task changed at handover.

## 0.10.2 — 2026-12-11

### Added
- The Next card (`/village:status`, `/village:mode`, the end of `/village:init`) and the reminder at the start of a session show the installed version, for example `Village 0.10.2 · Explain only · automation`.

## 0.10.1 — 2026-12-11

### Fixed
- `/village:explain` made the whole repo read-only, so another Claude Code session working on the same repo could not change code until the explanation finished. The lock now belongs to the session that explains (`.code-village/explain/locks/<session id>.json`); other sessions are never blocked. A lock left by an interrupted explanation lapses after 2 hours. On Claude Code older than 2.1.9 (no session id for skills) it holds every session, for at most 30 minutes.

## 0.10.0 — 2026-12-11

### Added
- **Three ways of working**, picked at `/village:init` and switched with the new `/village:mode`: **Write code + explain** (the full route, every step approved), **Write code fast** (you approve the plan and the merge; the steps run, are tested, reviewed and committed without stopping, and stop only when something fails), and **Explain only** (no code changes).
- **A "Next" card** at the end of `/village:init`, `/village:mode`, `/village:status` and every finished task: the way of working, where things stand and the exact command to type next. Every Claude Code session in a Village repo opens with a one-line reminder of it.
- `/village:explain` works without `/village:init`: it sets the repo up for explaining only, read-only, without questions.

### Changed
- `/village:init` asks one question first (how you want to work), then at most four, with the detected answers suggested; everything else takes its default. It no longer lists the files it created or the settings it chose.
- Village keeps chat messages to three lines outside letters and explanations, without narrating agent hand-offs, and ends every message that waits for you with **Next:**.

## 0.9.1 — 2026-12-11

### Fixed
- After a plugin update, the dashboard kept running the old version's hub (it lives for up to 8 idle hours). The new version now asks the old hub to stop and starts its own, unless a letter is waiting on the dashboard, in which case it switches once the letter is answered. Hubs from 0.9.0 and earlier cannot be asked: stop them once with `pkill -f "village.*server/hub.py"` (the dashboard link says so when it happens).

## 0.9.0 — 2026-12-11

### Added
- **Explain a flow across repos**: `/village:explain the sync inventory flow` follows one flow from start to end through every repo in `project.json`, as the code is today. The map holds only that flow: one lane per repo (plus one for brokers, databases and outside services), the steps numbered on the lines in the order they happen, and a few neighbours in grey where the flow plugs in. The explanation walks the same numbered steps, says what travels between repos and where it can break.
- **A person's work across repos**: `/village:explain the part @alice just added` looks in every listed repo and keeps each repo's commits apart.
- `explain.py select` takes `--flow`, `--add` (add a repo's part) and `--all-repos`; `map.py edge --step` numbers a step and `map.py layout --lanes` lays a map out in lanes; Mermaid diagrams group parts by repo.
- The MCP tool `dashboard_url` takes `explain` and returns a link that opens that explanation.

### Fixed
- In an explanation that spans repos, each part's diff comes from the commits in its own repo; a part in a repo without explained commits opens on its file instead of an empty diff.

## 0.8.0 — 2026-12-10

### Added
- **`/village:explain`**: explains part of a codebase without changing any code, for example `/village:explain the part @alice just added`, `PR #123`, `v1.2..HEAD` or `src/payments`. It finds the commits (by GitHub login, name, email, pull request, range or path), and the explainer draws a code map where that part has its own colour and stays connected to everything it touches. A panel in the corner of the dashboard explains the technology behind it (for example NATS JetStream), lists its features and marks the ones this code uses; click a feature to see which parts rely on it. Each part has a note, and its diff shows only what those commits changed. The written explanation opens as the map's **Overview**.
- While an explanation is running the guard keeps the project read-only: no code changes, no commits, no new branches.
- `tools/explain.py` keeps the records in `.code-village/explain/<slug>/`; `tools/map.py --map` draws a map in another file.

## 0.7.0 — 2026-12-08

### Added
- **My idea** at the plan gate: describe your own approach; the planner reviews its strengths, weaknesses and feasibility, compares it with the recommended one, and saves the coding rules it shows you did not know yet in `.code-village/learning.jsonl` (`tools/learning.py`) for quizzes later.
- **Patch letters**: every automatic patch round after Judging now comes to you as a PATCH letter (gate G3-P) before it can reach the merge.
- **Two approaches at the plan gate**: the planner compares two real approaches with their trade-offs and recommends one; you can pick the other.
- **Light mode** for plans with usage limits: `"mode": "light"` in `project.json`, or `/village:start <task> --light`. Every question and gate stays; tests, reviews, patch rounds and the handover cost less.
- **Codebase tour**: before the understanding gate, the explainer explains in plain words how the parts the task touches work today. It opens from Records on the dashboard.
- **Plain-language guide** (`templates/plain-language.md`) for everything the human reads: the point first, short sentences, a **New words** box, everyday comparisons. Step cards start with **In short** and **Where this fits**.
- **Explanation language**: each project chooses the language of answers, the tour and the handover (`language.explain`, English by default). The help desk label follows it.
- A start-up warning when Python 3.10+ is missing, and a Python check in `/village:init` and `/village:status`.

### Changed
- Waiting at a gate costs less: Claude checks every 5 minutes instead of 2, at most 3 times (once in light mode), then ends its turn; after you stamp, any message resumes the run.
- The evaluator writes a **report card** from the evidence the step reviews and tests already produced (no second quality-tool run), with a plain sentence per score.
- Every scoring criterion uses a 0–10 scale; the threshold stays 9.
- The Q&A log uses `**Q:**` / `**A:**` markers in every language (old logs still load).
- If Python is too old or the guard cannot load, the guard now asks before every command and file change instead of doing nothing.

### Fixed
- Diacritics (Vietnamese and others) in code, diffs and the help desk on the dashboard.
- The paper view's roof still showed the old name.

### Removed
- The old static mockup in `ui/mockup/`.

## 0.6.0

### Added
- **Code map**: a split screen with the code on one side and a growing network of the parts the task touches on the other, kept up to date by the agents through `tools/map.py`.

## 0.5.x and earlier

The gated route (context, interrogation, plan, steps, judging, handover, merge), the seven agents, the guard hook, the dashboard (3D snow globes and a paper view), lessons, rules, the quality tool and multi-repo support.
