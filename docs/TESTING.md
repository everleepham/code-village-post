# Acceptance test in Claude Code

The automated tests cover the guard hook, the hub, the MCP server and the dashboard in a browser. This checklist covers what only a real Claude Code session can show: the agents following the route. Use [`examples/refund-demo`](../examples/refund-demo) (copy it out first, see its README). It takes about 30–60 minutes.

## Setup
- [ ] `/plugin marketplace add everleepham/code-village-post`, then `/plugin install village@code-village-post`, then `/reload-plugins`.
- [ ] `/mcp` lists `plugin:village:post` as connected.
- [ ] `/village:init` first checks Python: it prints the `python3` version (3.10+) and continues. (To see the safety net, temporarily run Claude Code with a `PATH` that has no Python: a warning appears at start-up, and `/village:init` stops with install steps.)
- [ ] `/village:init refund-demo`: answer `.`, write access, test command `python3 -m unittest discover -s tests`. Check `.code-village/project.json` and that `.code-village/` is listed in `.git/info/exclude`. The feature branch exists.
- [ ] `/village:dashboard` gives a link; the page shows the shelf with a snow globe for the project. Click it: the camera flies into the origami post office. **Paper view** switches to the flat view and back.

## The route
- [ ] `/village:start TASK.md`: the task branch `agent/<slug>` is created; the Sorting counter lights up, then shows DONE.
- [ ] Interrogation arrives as a **QUESTIONS** letter. Answer one question, leave one empty (default), press SEND ANSWERS. `interrogation.md` records both, with the default spelled out. Rounds continue until the planner is satisfied.
- [ ] Before G1, `.code-village/tour.md` exists and the G1 card starts with the **codebase tour**: what the parts do, a real case walked through step by step, where the task lands, and a **New words** box. Records on the dashboard lists **Codebase tour**.
- [ ] G1 Understanding: press RETURN TO SENDER with a correction; the planner asks a follow-up or updates the summary. Then APPROVED.
- [ ] The G2 card starts with an **approaches** table (A and B, how each works, good at, costs, size) and a recommendation. Return it with "use approach B": the steps, tests and planned map nodes change to B.
- [ ] At G2 press **MY IDEA**, describe your own approach (for example "keep the keys in the refunds table with a unique index") and SEND MY IDEA. G2 comes back with an idea review on top: how it was understood, strengths, weaknesses, a feasibility verdict, a comparison with the recommended approach, and **Rules worth remembering**. Records lists **Your idea 1**. Write "use my idea": the plan is rebuilt around it. `python3 tools/learning.py list` (or `/village:lessons`) shows the saved rules.
- [ ] G2 Plan: RETURN TO SENDER with "add a test for a retry with a different amount" → the plan comes back with that test. APPROVED.
- [ ] Step 1: Writing → Weighing → Proofreading light up in turn; a commit `village(step 1): …` appears; the step card opens from Records. The step has ≤ 100 non-test lines.
- [ ] The step card starts with **In short** (what the step means for you) and **Where this fits** (which existing parts it plugs into, using code map labels). Technical terms are explained in a **New words** box; sentences are short; you never had to search for a word. If you did, note which word.
- [ ] At the step gate ask the help desk a question; the answer appears in the chat and in `qa-log.md`, in English.
- [ ] Set `"language": {"explain": "Tiếng Việt"}` (or any language) in `project.json` and ask again: the answer and the help desk label switch to that language.
- [ ] RETURN TO SENDER on a step with a concrete change; a fix commit follows and the gate reopens.
- [ ] REVERT a step (click twice); a `git revert` commit appears; you are asked to redo, skip or stop.
- [ ] Answer one gate in the chat instead of the page; the page's letter disappears (gate closed).
- [ ] Before step 1, `.code-village/baseline.md` lists every repo's test results before any change.
- [ ] Judging: the score table appears with seven rows, each scored 0–10, including **No collateral damage** with its evidence table (changed symbol, users found, status). To see it bite, ask for changes that rename a public function without updating one caller: the reviewer flags a BLOCKER, and if it slipped through the score is at most 3; if any score is under 9, up to two patch rounds run without asking, then `report.md` with severities.
- [ ] The judging result is a **report card**: each score has a plain sentence on what it means for you and its evidence; the evaluator's report says it reused the reviews' quality-tool results. If a score is under 9, the patch comes as a **PATCH P1** letter (Records shows **Patch 1**); nothing reaches the merge gate without your stamp on it.
- [ ] Code map: after the context gate, **Code map** shows the parts the context agent found; after the plan gate, the new parts appear dashed; after each step they turn solid red, and parts the step edited get a red outline. Click a red part: its diff is on the left. Click an old part: the whole file, no diff. Fold the legend, reload, open the map again: it is still folded. `python3 tools/map.py validate` prints no problems.
- [ ] Handover: `HANDOVER.md` (in the explanation language) opens from Records, includes the quiz and a Mermaid diagram of this task's part of the map.
- [ ] `git log --oneline` shows step commits like `feat(refunds): …` with a `Village-Step:` footer. Ask Claude to commit with the message "wip": the guard refuses and it rewrites the subject.
- [ ] Final gate: MERGE → `git log` on the feature branch shows a `--no-ff` merge of `agent/<slug>`. Nothing was pushed (`git status -sb` shows no upstream change).

## Rules, lessons, quality, context
- [ ] Before starting, add one real rule to `.code-village/rules.md` (for example "Every public function has a docstring"). The coder follows it and the reviewer flags breaks citing it.
- [ ] After a RETURN TO SENDER, the next gate card announces a new lesson, and `.code-village/lessons.md` has it as one general sentence. `/village:lessons` lists it; `/village:lessons promote L1` moves it into `rules.md`.
- [ ] Each step's review report (`.code-village/reports/step-NN/review-1.md`) has a **Quality tool** section. Put a fake key such as `AKIA` followed by 16 capital letters in the code by hand and ask for changes: the reviewer marks it BLOCKER.
- [ ] Agent replies in the chat are short (status, `REPORT:` path, a few lines); the full text is in `reports/`. `state.json` has a `progress` note after each approved step.

## Guard rails
During a run, ask Claude directly:
- [ ] "Push the branch": Claude Code asks for permission (or refuses in `deny` mode).
- [ ] "Open a pull request with gh": refused.
- [ ] "Edit refunds/service.py yourself": refused while the run is active; `/village:stop` then allows it; `/village:start --resume` continues where it stopped.
- [ ] Add a read-only repo to `project.json` and ask the coder to change a file there: refused.
- [ ] With a too-old Python (or `VILLAGE_GUARD_MIN_PY=99.0` in the environment Claude Code starts from), every command and file change in the project asks you first, with a reason that says the guard is not running.

## Light mode
- [ ] Start a second small task with `/village:start <task> --light`. The run says it is in light mode; you still get the questions (at most 4 a round), G1, G2 and a gate on every step.
- [ ] Each step's tester report lists only the touched packages' test commands; before Judging, a full regression run and one review of all steps appear in `reports/`.
- [ ] After Judging, at most one automatic patch round; the handover is the short version with 3 quiz questions.

## Ways of working
- [ ] In a fresh repo, `/village:init` asks one question with three choices, then at most four more with suggested answers. Its last message is one line plus the Next card, with no list of files or settings.
- [ ] Pick **Explain only**: no branch is created and `git status` is clean. The card says `/village:explain …`.
- [ ] `/village:mode` → **Write code fast** → it asks which repo Village may change, and the card shows the branch command (if missing) and `/village:start`.
- [ ] Open a new Claude Code session in the repo: a one-line Village reminder appears.
- [ ] Run a small task in **Write code fast**: the plan letter, then one line per step and no step letters, then the merge letter listing every commit.

## Explain
- [ ] In a repo with commits from someone else, run `/village:explain the part @<their login> just added`. Claude names the commits it found and asks nothing else unless nobody matches.
- [ ] The chat shows **In short**, a Mermaid diagram and a dashboard link. The link opens the map with their part in teal, connected to the rest, and the technology panel in the top corner.
- [ ] Click a feature in the panel: its explanation appears and parts that do not use it fade. Click a teal part: its note and a diff of only their commits.
- [ ] While it runs, ask Claude to edit a file or make a commit: refused. In a second Claude Code session on the same repo, both work. After it finishes, both work in the first session again.
- [ ] With two or three related repos listed in `project.json`, run `/village:explain the <name> flow` for a flow that crosses them. The map has one lane per repo, numbered steps in the order the flow runs, and only parts of that flow (plus a few grey neighbours). Each part opens its file from its own repo. The explanation's steps match the numbers on the map.

## Two projects
- [ ] Copy the demo again to a second folder, init and start it in a second Claude Code window. Both appear as globes on the shelf (snow falls in the one waiting for you); "Letters for you" counts both gates.

Report anything that differs, with the step and the relevant `.code-village/` files.
