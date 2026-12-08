# Acceptance test in Claude Code

The automated tests cover the guard hook, the hub, the MCP server and the dashboard in a browser. This checklist covers what only a real Claude Code session can show: the agents following the route. Use [`examples/refund-demo`](../examples/refund-demo) (copy it out first, see its README). It takes about 30–60 minutes.

## Setup
- [ ] `/plugin marketplace add everleepham/code-village-post`, then `/plugin install village@code-village-post`, then `/reload-plugins`.
- [ ] `/mcp` lists `plugin:village:post` as connected.
- [ ] `/village:init refund-demo`: answer `.`, write access, test command `python3 -m unittest discover -s tests`. Check `.code-village/project.json` and that `.code-village/` is listed in `.git/info/exclude`. The feature branch exists.
- [ ] `/village:dashboard` gives a link; the page shows the shelf with a snow globe for the project. Click it: the camera flies into the origami post office. **Paper view** switches to the flat view and back.

## The route
- [ ] `/village:start TASK.md`: the task branch `agent/<slug>` is created; the Sorting counter lights up, then shows DONE.
- [ ] Interrogation arrives as a **QUESTIONS** letter. Answer one question, leave one empty (default), press SEND ANSWERS. `interrogation.md` records both, with the default spelled out. Rounds continue until the planner is satisfied.
- [ ] G1 Understanding: press RETURN TO SENDER with a correction; the planner asks a follow-up or updates the summary. Then APPROVED.
- [ ] G2 Plan: RETURN TO SENDER with "add a test for a retry with a different amount" → the plan comes back with that test. APPROVED.
- [ ] Step 1: Writing → Weighing → Proofreading light up in turn; a commit `village(step 1): …` appears; the step card opens from Records. The step has ≤ 100 non-test lines.
- [ ] At the step gate ask the help desk a question; the answer appears in the chat and in `qa-log.md`, in English.
- [ ] Set `"language": {"explain": "Tiếng Việt"}` (or any language) in `project.json` and ask again: the answer and the help desk label switch to that language.
- [ ] RETURN TO SENDER on a step with a concrete change; a fix commit follows and the gate reopens.
- [ ] REVERT a step (click twice); a `git revert` commit appears; you are asked to redo, skip or stop.
- [ ] Answer one gate in the chat instead of the page; the page's letter disappears (gate closed).
- [ ] Before step 1, `.code-village/baseline.md` lists every repo's test results before any change.
- [ ] Judging: the score table appears with seven rows, each scored 0–10, including **No collateral damage** with its evidence table (changed symbol, users found, status). To see it bite, ask for changes that rename a public function without updating one caller: the reviewer flags a BLOCKER, and if it slipped through the score is at most 3; if any score is under 9, up to two patch rounds run without asking, then `report.md` with severities.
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

## Two projects
- [ ] Copy the demo again to a second folder, init and start it in a second Claude Code window. Both appear as globes on the shelf (snow falls in the one waiting for you); "Letters for you" counts both gates.

Report anything that differs, with the step and the relevant `.code-village/` files.
