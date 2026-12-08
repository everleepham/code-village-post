# Village

A Claude Code plugin for **beginners and junior developers** who want Claude's help on real code *and* want to understand what it is doing, so they learn while it works.

It runs a small **post office of agents** on your coding tasks. It reads the task, grills you about edge cases until it truly understands, plans tiny steps with a test plan, and then codes, tests, reviews and commits **one step at a time**. After every step it stops at a gate and waits for your stamp, and you can ask *how* and *why* at any point. At the end a separate judge scores the work, a handover booklet explains it, and approving it merges the work into your feature branch, locally, with no push.

> Status: **0.6.0**: agents, skills, guard hooks, the post-office dashboard where you answer the interrogation and stamp each gate, and a code map that grows with every task. Everything falls back to the chat when the dashboard is not running. See [docs/TESTING.md](docs/TESTING.md) for the acceptance test and [examples/refund-demo](examples/refund-demo) for a project to try it on.

## Website

[`site/index.html`](site/index.html) is the project's one-page site (a live origami snow globe, the route, the counters, install steps and FAQ). It is a single static file, ready for GitHub Pages.

## Install

```text
/plugin marketplace add everleepham/code-village-post
/plugin install village@code-village-post
```

Or in one step on Claude Code 2.1.275 or later:

```text
/plugin install village --marketplace everleepham/code-village-post
```

Needs Python 3.10+ (`python3`, or `python` for the guard hook on Windows) for the guard hook and the dashboard. No other dependencies.

## Use

```text
/village:init                 # once per project: repos, access, test commands, branches
/village:start <task or path> # run the whole route
/village:start --resume       # pick up where you left off
/village:status               # where is everyone?
/village:ask <question>       # ask the explainer (answers in Vietnamese)
/village:dashboard            # open the post office in your browser
/village:stop [reason]        # pause the run; resume with /village:start --resume
/village:lessons [list|remove|edit|promote]   # curate what the team has learned
```

## The dashboard

![The shelf of snow globes](docs/shelf.png)

A shelf of **snow globes** in your browser, one per project. Snow falls harder in the globe that has a letter waiting for you. Click a globe and the camera flies inside, to an **origami post office**: seven paper counters (one per agent) around the post office, your desk in front. Counters light up while their agent works, and paper cranes carry each letter from counter to counter and finally to your desk.

![Inside a globe](docs/dashboard.png)

The letter itself lands in the panel on the right. Stamp it **APPROVED**, **RETURN TO SENDER** (with a note), **REVERT**, or at the end **MERGE**. Ask the help desk anything about the letter and the explainer answers right there, in Vietnamese. The route of postage stamps along the bottom shows where the task is; the side shows scores, delivered letters and every record. Every project is its own globe, so two teams can run side by side. When you stamp, the rubber stamp comes down on the envelope inside the globe and the envelope flies off to the next counter.

No WebGL, reduced motion turned on, or a preference for flat pages? The **paper view** (a cut-paper diorama of the same post office) opens instead, and the two views switch with one button. Three.js is bundled with the plugin (`ui/dashboard/vendor/`, MIT), so the dashboard works offline.

How it works: the plugin ships a small MCP server (`server/mcp_server.py`). On first use it starts a **hub** (`server/hub.py`) in the background, shared by all your sessions. The hub listens on `127.0.0.1:7788` only (change with `VILLAGE_PORT`), checks the `Host` header, and requires a per-user token stored in `~/.code-village/token` on every API call, so other web pages cannot read your projects or stamp a gate. It stops by itself after 8 idle hours. Logs go to `~/.code-village/hub.log`. Interrogation rounds arrive as a QUESTIONS letter: answer each question or leave it empty to accept the planner's suggested default.

### The code map

Press **Code map** in either view for a split screen: the code on the left, a small network of the parts of your codebase that this task touches on the right. The context agent draws the existing parts it found (labels of three words at most, one short line each), the planner adds the parts the plan will create as dashed outlines, and the coder fills them in as each step lands. Parts that were already there never move; new ones attach next to what they connect to.

- **Red**: new in this task. **Red outline**: changed by this task. **Other colours**: added by earlier tasks, one colour per task. **Dashed**: planned, or outside the project.
- Click a part to see its files. Parts this task added or changed open on the **diff** against the feature branch; the rest open on the whole file. Secret files (`.env`, keys, credentials) are never shown.
- **This task only** fades everything not next to the task; **Replay growth** rebuilds the map task by task. The legend in the corner folds away and remembers it.

The map lives in `.code-village/map.json` and is edited only through `tools/map.py`, which keeps labels short. The explainer puts this task's part of it in `HANDOVER.md` as a Mermaid diagram.

## The route

| Phase | Who | What happens | Gate |
|---|---|---|---|
| Context | `context` | Maps every listed repo: structure, conventions, tests, touch points, risks | |
| Interrogation | `planner` | Walks a fixed [edge-case checklist](templates/edge-case-checklist.md), at most 6 questions a round, each with a suggested default, until nothing is vague | **G1** "Is this exactly what you want?" |
| Plan | `planner` | Steps of at most 100 changed lines each, plus a test plan that covers every rule and edge case | **G2** approve, or add/remove tests and reshape steps |
| Steps 1..N | `coder` → `tester` → `reviewer` | Code one step; write the approved tests and run every touched repo's suite; review step N and its interaction with steps 1..N-1; fix loops; commit | **G3** after every step: approve, request changes, revert, or ask |
| Judging | `evaluator` | Scores 7 criteria with a [rubric](templates/rubric.md), the last one from 0 to 10. Any score under 9 triggers an automatic patch round (code → test → review), at most 2; then a short report with severities | |
| Handover | `explainer` | `HANDOVER.md` in Vietnamese: architecture, flow diagram, each step and why, decisions, how to run, risks, a self-check quiz | |
| Merge | Postmaster | Approving merges `agent/<task>` into your feature branch with `--no-ff` | **G4** Merge = approve |

Scoring criteria: fit to the brief, security, readability, reusability and extensibility, clear and simple flow, practicality, and **no collateral damage** (0–10): every suite that was green before the task (the tester records a baseline first) must still be green, and every user of a changed function, endpoint, config key or schema, in every listed repo, must be updated or still compatible.

## Agents

| Agent | Writes? | Job |
|---|---|---|
| `context` | no | Sorting clerk: reads the brief and the repos |
| `planner` | no | Asks the hard "what happens when…?" questions, then plans steps and tests |
| `coder` | code only | Implements one step under the line limit; never writes tests, never commits |
| `tester` | tests only | Implements the approved test rows and runs the regression suites |
| `reviewer` | no | Reviews step N, then steps 1..N together, for bugs, security holes and drift |
| `evaluator` | no | Scores against the rubric; writes the problem report when needed |
| `explainer` | no | Answers your questions in Vietnamese, grounded in the diff; writes the handover |

The main session acts as the **Postmaster**: it delegates, keeps the records in `.code-village/`, commits approved steps and runs the gates. It never edits code itself during a run.

## The team gets better over time

- **Project rules.** `.code-village/rules.md` (plus any team conventions file you list in `rules_files`) holds the rules your reviewers actually enforce. Every agent reads it before it starts.
- **Lessons learned.** Each time you press RETURN TO SENDER or REVERT, each BLOCKER/MAJOR the reviewer catches, and each score under the threshold becomes one general sentence in `.code-village/lessons.md` (`L12 · seen ×2 — Validate the Idempotency-Key length before using it as a cache key`). Every agent reads it, so the same mistake is not made in the next step or the next task. The gate card announces new lessons so you can veto them; `/village:lessons promote L12` turns one into a permanent rule.
- **Go and Python packs.** [`templates/lang/`](templates/lang) gives the coder, tester and reviewer language-specific checklists (error wrapping, contexts and goroutine leaks, `-race`; mutable defaults, timeouts, unsafe deserialization…).
- **Quality tool.** [`tools/quality.py`](tools/quality.py) scans the task diff for secrets and runs whichever of `gofmt`, `go vet`, `staticcheck`, `gosec`, `ruff`, `bandit`, `mypy` are installed, printing a short table. The reviewer runs it on every step (a secret is a BLOCKER) and the evaluator uses it for scoring. Nothing is auto-fixed; missing tools are skipped.

## Light on context

Agents write their full reports to `.code-village/reports/…` and hand the Postmaster only a status line and a ten-line summary. The Postmaster passes file paths instead of file contents, and after every approved step writes a short `progress` note to `state.json`, so `/compact` or `/village:start --resume` never loses the thread. This matters on plans with usage limits.

## Several repos, several projects

`/village:init` records the repos a project touches in `.code-village/project.json` (see the [example](templates/project.example.json)). Each repo is `write` or `read`; agents may read every listed repo but change only `write` repos, and anything not listed is off limits. Each write repo gets the same feature branch and task branch names.

The plugin is installed once per user, so any repo can open its own post office. To run two projects in parallel, open each repo in its own Claude Code window: one team per repo.

## Safety rails (enforced by a hook, not just asked for)

The [guard hook](hooks/guard.py) runs before every Bash and file-writing tool call in a Village project:

- **Always blocked:** creating or merging pull/merge requests (`gh pr create`, `glab mr create`, the PR APIs).
- **Needs your OK** (or blocked, with `"git": {"restricted_mode": "deny"}`): `git push`, rebase, amend, `reset` to a commit, deleting or force-moving branches and tags, `clean -f`, discarding changes, dropping stashes, and merging into a protected branch.
- **Write scope:** only `write` repos and `.code-village/`; the tester writes only files matching `test_globs`; the coder does not write tests; read-only agents write only their reports under `.code-village/`; the Postmaster writes only records while a run is active.
- **Commit messages** follow Conventional Commits, `<type>(<scope>): <summary>` (for example `feat(refunds): reject duplicate refunds`); other subjects are refused and the agent rewrites them. Turn it off with `"git": {"commit_convention": "none"}` if your team uses another convention.
- Merge conflicts stop the run and are reported to you, never resolved silently.

Outside Village projects the hook stays silent.

## Records

Everything lives in `.code-village/` in the main repo, which `/village:init` excludes from git locally: the brief, the context report, every interrogation round, the understanding summary, the plan, the code map (`map.json`), one card per step, evaluations, the report, `HANDOVER.md`, `qa-log.md` (every question you asked) and `decisions.md` (every gate decision). `state.json` ([schema](templates/state-schema.md)) is what the dashboard reads.

## Develop

```bash
python3 -m unittest discover -s tests -v   # guard, hub, MCP server; the browser test runs if Playwright is installed
claude plugin validate .
VILLAGE_PORT=7790 python3 server/hub.py    # run a hub by hand; the link is printed on stderr
```

`ui/mockup/index.html` is the static design with sample data; `ui/dashboard/index.html` is the live page the hub serves.

## License

[MIT](LICENSE)
