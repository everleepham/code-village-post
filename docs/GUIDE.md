# Village guide

The details behind the [README](../README.md).

## Install notes

Village needs **Python 3.10+, runnable as `python3`**: the safety guard and the dashboard run on it. `/village:init` checks it, and Claude Code shows a warning at start-up if it is missing. Without Python the guard cannot run, and Claude Code does not block on a hook that cannot run, so the rules would be off; with a too-old Python the guard asks you before every command and file change instead.

On Claude Code 2.1.275 or later you can also install in one step: `/plugin install village --marketplace everleepham/code-village-post`.

## Three ways of working

`/village:init` asks this first; `/village:mode` switches later. It is stored as `style` in `.code-village/project.json`.

- **Write code + explain** (`learn`): the full route. Questions until nothing is vague, a tour of the code, the plan, then small steps you approve one by one, each with a card that explains it, and a handover with a quiz. The best way to learn a codebase while you work in it.
- **Write code fast** (`fast`): the same safety, fewer stops. A few questions only if their answer changes what gets built, then the plan (with a 3-line "what I understood" on top). After you approve it, every step is coded, tested, reviewed and committed without a letter; you get one line per step. Village stops early only when a step keeps failing, the review finds a blocker, or a step must be split. Patch rounds run the same way. The final letter lists every step and patch commit, and nothing reaches your feature branch until you approve the merge. It runs in light mode.
- **Explain only** (`explain`): Village never changes code. Use `/village:explain` and `/village:ask`. Every repo is read-only and no branch is created. `/village:explain` sets this up by itself in a repo without Village.

Every Village command that leaves you to act ends with a short **Next** card: the way of working, where things stand and the exact command to type. `/village:status` shows it too, and each new Claude Code session opens with a one-line reminder.

## Written for beginners

Everything you read follows one [plain-language guide](../templates/plain-language.md): the point first, short sentences, real names and values, a **New words** box for each technical term, and an everyday comparison for each new idea. You learn the codebase as you go: the tour before you approve the understanding, a **Where this fits** line on every step card, and the handover at the end.

## Your own idea at the plan gate

At the plan gate you can press **My idea** and describe how you would build it. The planner reviews it like a senior colleague: how it understood your idea, its strengths, its weaknesses with concrete cases, whether it is feasible here (or what would have to change), and how it compares with the recommended approach. You can then choose your idea, and the plan is rebuilt around it.

When a weakness comes from a coding rule you may not know yet (for example "check the key before any money moves"), the planner explains it and saves it in `.code-village/learning.jsonl` through `tools/learning.py`. `/village:lessons` lists them under **Rules you picked up**. They are kept for quizzes later.

## The dashboard

![The shelf of snow globes](shelf.png)

A shelf of **snow globes** in your browser, one per project. Snow falls harder in the globe that has a letter waiting for you. Click a globe and the camera flies inside, to an **origami post office**: seven paper counters (one per agent) around the post office, your desk in front. Counters light up while their agent works, and paper cranes carry each letter from counter to counter and finally to your desk.

![Inside a globe](dashboard.png)

The letter itself lands in the panel on the right. Stamp it **APPROVED**, **RETURN TO SENDER** (with a note), **REVERT**, or at the end **MERGE**. Ask the help desk anything about the letter and the explainer answers right there, in your explanation language. The route of postage stamps along the bottom shows where the task is; the side shows scores, delivered letters and every record. Every project is its own globe, so two teams can run side by side. When you stamp, the rubber stamp comes down on the envelope inside the globe and the envelope flies off to the next counter.

No WebGL, reduced motion turned on, or a preference for flat pages? The **paper view** (a cut-paper diorama of the same post office) opens instead, and the two views switch with one button. Three.js is bundled with the plugin (`ui/dashboard/vendor/`, MIT), so the dashboard works offline.

How it works: the plugin ships a small MCP server (`server/mcp_server.py`). On first use it starts a **hub** (`server/hub.py`) in the background, shared by all your sessions. The hub listens on `127.0.0.1:7788` only (change with `VILLAGE_PORT`), checks the `Host` header, and requires a per-user token stored in `~/.code-village/token` on every API call, so other web pages cannot read your projects or stamp a gate. It stops by itself after 8 idle hours. Logs go to `~/.code-village/hub.log`. Interrogation rounds arrive as a QUESTIONS letter: answer each question or leave it empty to accept the planner's suggested default.

### The code map

![The code map](code-map.png)

Press **Code map** in either view for a split screen: the code on the left, a small network of the parts of your codebase that this task touches on the right. The context agent draws the existing parts it found (labels of three words at most, one short line each), the planner adds the parts the plan will create as dashed outlines, and the coder fills them in as each step lands. Parts that were already there never move; new ones attach next to what they connect to.

- **Red**: new in this task. **Red outline**: changed by this task. **Other colours**: added by earlier tasks, one colour per task. **Dashed**: planned, or outside the project.
- Click a part to see its files. Parts this task added or changed open on the **diff** against the feature branch; the rest open on the whole file. Secret files (`.env`, keys, credentials) are never shown.
- **This task only** fades everything not next to the task; **Replay growth** rebuilds the map task by task. The legend in the corner folds away and remembers it.

The map lives in `.code-village/map.json` and is edited only through `tools/map.py`, which keeps labels short. The explainer puts this task's part of it in `HANDOVER.md` as a Mermaid diagram.

### Explain a part without coding

![The explain view](explain.png)

`/village:explain` is for reading code, not writing it. Point it at a part of the codebase in plain words:

```
/village:explain the part @alice just added
/village:explain PR #123
/village:explain v1.2..HEAD
/village:explain src/payments
```

It finds the commits (a GitHub login is matched through the author's name or the `users.noreply.github.com` email; a pull request is fetched into `refs/village/pr-<n>`), and the explainer reads them and the code around them. The dashboard opens a code map of the repo where **that part is teal** (new parts filled, changed parts outlined) and stays connected to the parts it uses, so you can see where it plugs in.

The panel in the top corner explains the **technology behind it** in plain words. In a library for NATS JetStream, for example, it says what JetStream is, lists its main features (streams, consumers, acknowledgements, max deliveries…) and marks with ✓ the ones the explained code uses. Click a feature to read what it does and to fade every part that does not use it. Each part of the map has a short note; its diff shows only what the explained commits changed, not later work. **Overview** shows the full explanation: in short, who changed what, how it connects, the technology behind it, why it was probably done this way, what is worth checking, new words and sources.

#### A flow across several repos

![A flow across three repos](explain-flow.png)

Ask for a flow by name and Village follows it from start to end, through every repo listed in `.code-village/project.json`:

```
/village:explain the sync inventory flow
/village:explain how an order reaches the warehouse
```

The explainer starts at the flow's entry point and follows the calls. When the flow leaves a repo (an HTTP call, a published message, a shared table) it finds the receiving side in the other repos and keeps going. The map then holds **only that flow**:

- **One lane per repo.** Brokers, databases and outside services the flow passes through share one more lane.
- **The steps are numbered on the lines** in the order they happen, so the flow reads left to right, stepping down into the next repo.
- **A few neighbours in grey** show where the flow plugs into the rest.

Click a part to read its file in its own repo. The explanation follows the same numbered steps and says what travels between the repos. It also says which repo owns the data, and what happens when a hop fails or runs twice.

To trace a flow, every repo it passes through must be listed in `project.json` (read-only access is enough). If it reaches a repo that is not listed, the explanation says so.

A person's work across repos works the same way. `/village:explain the part @alice just added` looks in every listed repo, and each part's diff shows only the commits in its own repo.

Nothing in the code changes. While the explanation is being written, the guard refuses code edits, commits and new branches **in the Claude Code session that explains**; other sessions on the same repo keep working as usual. The lock lifts when the explanation is finished, and a lock left by an interrupted explanation lapses after 2 hours. (On Claude Code older than 2.1.9, which does not tell skills the session id, the lock holds every session for at most 30 minutes.) Explanations stay in `.code-village/explain/` and can be reopened from the map's menu. `/village:explain list` lists them.

## The route

| Phase | Who | What happens | Gate |
|---|---|---|---|
| Context | `context`, `explainer` | Maps every listed repo: structure, conventions, tests, touch points, risks. The explainer turns it into a **codebase tour** in your language: what the parts do and how a request flows through them today | |
| Interrogation | `planner` | Walks a fixed [edge-case checklist](../templates/edge-case-checklist.md), at most 6 questions a round, each with a suggested default, until nothing is vague | **G1** "Is this exactly what you want?" |
| Plan | `planner` | Two real approaches compared side by side (how each works, what it is good at, what it costs) and a recommendation; then steps of at most 100 changed lines each, plus a test plan that covers every rule and edge case | **G2** approve, pick the other approach, add/remove tests and reshape steps, or press **My idea** to propose your own approach |
| Steps 1..N | `coder` → `tester` → `reviewer` | Code one step; write the approved tests and run every touched repo's suite; review step N and its interaction with steps 1..N-1; fix loops; commit | **G3** after every step: approve, request changes, revert, or ask |
| Judging | `evaluator` | A **report card**: 7 criteria scored 0 to 10 with a [rubric](../templates/rubric.md), built on the evidence the step reviews and tests already produced, each with a plain sentence on what it means for you. Any score under 9 starts an automatic patch round (code → test → review), at most 2, and every patch comes to you as a **PATCH** letter before it can reach the merge; then a short report with severities | **G3-P** after every patch |
| Handover | `explainer` | `HANDOVER.md` in your explanation language: architecture, flow diagram, each step and why, decisions, how to run, risks, a self-check quiz | |
| Merge | Postmaster | Approving merges `agent/<task>` into your feature branch with `--no-ff` | **G4** Merge = approve |

Scoring criteria: fit to the brief, security, readability, reusability and extensibility, clear and simple flow, practicality, and **no collateral damage**, each from 0 to 10. No collateral damage means every suite that was green before the task (the tester records a baseline first) must still be green, and every user of a changed function, endpoint, config key or schema, in every listed repo, must be updated or still compatible.

## Agents

| Agent | Writes? | Job |
|---|---|---|
| `context` | no | Sorting clerk: reads the brief and the repos |
| `planner` | no | Asks the hard "what happens when…?" questions, then plans steps and tests |
| `coder` | code only | Implements one step under the line limit; never writes tests, never commits |
| `tester` | tests only | Implements the approved test rows and runs the regression suites |
| `reviewer` | no | Reviews step N, then steps 1..N together, for bugs, security holes and drift |
| `evaluator` | no | Writes the report card from the existing evidence; writes the problem report when needed |
| `explainer` | no | Answers your questions in your language, grounded in the diff; writes the handover |

The main session acts as the **Postmaster**: it delegates, keeps the records in `.code-village/`, commits approved steps and runs the gates. It never edits code itself during a run.

## The team gets better over time

- **Project rules.** `.code-village/rules.md` (plus any team conventions file you list in `rules_files`) holds the rules your reviewers actually enforce. Every agent reads it before it starts.
- **Lessons learned.** Each time you press RETURN TO SENDER or REVERT, each BLOCKER/MAJOR the reviewer catches, and each score under the threshold becomes one general sentence in `.code-village/lessons.md` (`L12 · seen ×2 — Validate the Idempotency-Key length before using it as a cache key`). Every agent reads it, so the same mistake is not made in the next step or the next task. The gate card announces new lessons so you can veto them; `/village:lessons promote L12` turns one into a permanent rule.
- **Go and Python packs.** [`templates/lang/`](../templates/lang) gives the coder, tester and reviewer language-specific checklists (error wrapping, contexts and goroutine leaks, `-race`; mutable defaults, timeouts, unsafe deserialization…).
- **Quality tool.** [`tools/quality.py`](../tools/quality.py) scans the task diff for secrets and runs whichever of `gofmt`, `go vet`, `staticcheck`, `gosec`, `ruff`, `bandit`, `mypy` are installed, printing a short table. The reviewer runs it on every step (a secret is a BLOCKER) and the evaluator uses it for scoring. Nothing is auto-fixed; missing tools are skipped.

## Light mode

For plans with usage limits (for example Pro), set `"mode": "light"` in `project.json`, or run one task with `/village:start <task> --light`. You still get every question, the understanding gate, the plan gate, a review and your stamp on every step, and the merge gate. Light saves usage behind the scenes:

- each step runs only the tests of the packages it touched, and the full test suites run once before Judging;
- each step's review covers that step (and anything that uses what it changed); the review of all steps together runs once before Judging;
- at most 4 questions a round, only on the edge-case groups that matter for this task;
- 2 fix attempts per step and 1 automatic patch round instead of 3 and 2;
- a shorter codebase tour and handover;
- planner, reviewer and evaluator run on Sonnet instead of your session's model, where Claude Code allows it.

## What costs usage

The dashboard costs **no tokens**. The 3D globes, the paper view and the code map run in your browser, served by a small local Python server; Claude never sees them. What costs usage is the agents' work, and waiting: while a letter is on your desk, Claude checks the gate every 5 minutes, and each check re-reads the conversation. So Claude waits at most about 15 minutes (5 in light mode), then stops and tells you. Stamp the letter whenever you are ready, then send any message (for example `go`) and the run picks up your stamp.

## Light on context

Agents write their full reports to `.code-village/reports/…` and hand the Postmaster only a status line and a ten-line summary. The Postmaster passes file paths instead of file contents, and after every approved step writes a short `progress` note to `state.json`, so `/compact` or `/village:start --resume` never loses the thread. This matters on plans with usage limits.

## Several repos, several projects

`/village:init` records the repos a project touches in `.code-village/project.json` (see the [example](../templates/project.example.json)). Each repo is `write` or `read`; agents may read every listed repo but change only `write` repos, and anything not listed is off limits. Each write repo gets the same feature branch and task branch names.

The plugin is installed once per user, so any repo can open its own post office. To run two projects in parallel, open each repo in its own Claude Code window: one team per repo.

## Safety rails (enforced by a hook, not just asked for)

The [guard hook](../hooks/guard.py) runs before every Bash and file-writing tool call in a Village project:

- **Always blocked:** creating or merging pull/merge requests (`gh pr create`, `glab mr create`, the PR APIs).
- **Needs your OK** (or blocked, with `"git": {"restricted_mode": "deny"}`): `git push`, rebase, amend, `reset` to a commit, deleting or force-moving branches and tags, `clean -f`, discarding changes, dropping stashes, and merging into a protected branch.
- **Write scope:** only `write` repos and `.code-village/`; the tester writes only files matching `test_globs`; the coder does not write tests; read-only agents write only their reports under `.code-village/`; the Postmaster writes only records while a run is active.
- **Commit messages** follow Conventional Commits, `<type>(<scope>): <summary>` (for example `feat(refunds): reject duplicate refunds`); other subjects are refused and the agent rewrites them. Turn it off with `"git": {"commit_convention": "none"}` if your team uses another convention.
- Merge conflicts stop the run and are reported to you, never resolved silently.

Outside Village projects the hook stays silent.

## Records

Everything lives in `.code-village/` in the main repo, which `/village:init` excludes from git locally: the brief, the context report, the codebase tour (`tour.md`), every interrogation round, the understanding summary, the plan, the code map (`map.json`), one card per step, evaluations, the report, `HANDOVER.md`, `qa-log.md` (every question you asked) and `decisions.md` (every gate decision). `state.json` ([schema](../templates/state-schema.md)) is what the dashboard reads.

## Running the hub by hand

```bash
VILLAGE_PORT=7790 python3 server/hub.py    # the link is printed on stderr
```

`ui/dashboard/index.html` (3D) and `ui/dashboard/paper.html` (paper) are the pages the hub serves.

After a plugin update, the first Village command replaces the old version's hub with the new one, unless a letter is waiting on the dashboard (then it switches once the letter is answered). A hub from 0.9.0 or earlier cannot be replaced this way; stop it once with `pkill -f "village.*server/hub.py"`.
