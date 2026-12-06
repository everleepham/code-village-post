# Code Village Post

A Claude Code plugin that runs a small **post office of agents** on your coding tasks. It reads the task, grills you about edge cases until it truly understands, plans tiny steps with a test plan, and then codes, tests, reviews and commits **one step at a time**. After every step it stops at a gate and waits for your stamp, and you can ask *how* and *why* at any point. At the end a separate judge scores the work, a handover booklet explains it, and approving it merges the work into your feature branch, locally, with no push.

> Status: **M1** (agents, skills, guard hooks; gates run in the chat). The paper post-office dashboard is M2; see [`ui/`](ui/).

## Install

```text
/plugin marketplace add everleepham/code-village-post
/plugin install village@code-village-post
```

Or in one step on Claude Code 2.1.275 or later:

```text
/plugin install village --marketplace everleepham/code-village-post
```

Needs `python3` (3.8+) on your PATH for the guard hook. No other dependencies.

## Use

```text
/village:init                 # once per project: repos, access, test commands, branches
/village:start <task or path> # run the whole route
/village:start --resume       # pick up where you left off
/village:status               # where is everyone?
/village:ask <question>       # ask the explainer (answers in Vietnamese)
```

## The route

| Phase | Who | What happens | Gate |
|---|---|---|---|
| Context | `context` | Maps every listed repo: structure, conventions, tests, touch points, risks | |
| Interrogation | `planner` | Walks a fixed [edge-case checklist](templates/edge-case-checklist.md), at most 6 questions a round, each with a suggested default, until nothing is vague | **G1** "Is this exactly what you want?" |
| Plan | `planner` | Steps of at most 100 changed lines each, plus a test plan that covers every rule and edge case | **G2** approve, or add/remove tests and reshape steps |
| Steps 1..N | `coder` → `tester` → `reviewer` | Code one step; write the approved tests and run every touched repo's suite; review step N and its interaction with steps 1..N-1; fix loops; commit | **G3** after every step: approve, request changes, revert, or ask |
| Judging | `evaluator` | Scores 6 criteria 1–10 with a [rubric](templates/rubric.md). Any score under 9 triggers an automatic patch round (code → test → review), at most 2; then a short report with severities | |
| Handover | `explainer` | `HANDOVER.md` in Vietnamese: architecture, flow diagram, each step and why, decisions, how to run, risks, a self-check quiz | |
| Merge | Postmaster | Approving merges `agent/<task>` into your feature branch with `--no-ff` | **G4** Merge = approve |

Scoring criteria: fit to the brief, security, readability, reusability and extensibility, clear and simple flow, practicality.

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

## Several repos, several projects

`/village:init` records the repos a project touches in `.code-village/project.json` (see the [example](templates/project.example.json)). Each repo is `write` or `read`; agents may read every listed repo but change only `write` repos, and anything not listed is off limits. Each write repo gets the same feature branch and task branch names.

The plugin is installed once per user, so any repo can open its own post office. To run two projects in parallel, open each repo in its own Claude Code window: one team per repo.

## Safety rails (enforced by a hook, not just asked for)

The [guard hook](hooks/guard.py) runs before every Bash and file-writing tool call in a Code Village project:

- **Always blocked:** creating or merging pull/merge requests (`gh pr create`, `glab mr create`, the PR APIs).
- **Needs your OK** (or blocked, with `"git": {"restricted_mode": "deny"}`): `git push`, rebase, amend, `reset` to a commit, deleting or force-moving branches and tags, `clean -f`, discarding changes, dropping stashes, and merging into a protected branch.
- **Write scope:** only `write` repos and `.code-village/`; the tester writes only files matching `test_globs`; the coder does not write tests; read-only agents never write; the Postmaster writes only records while a run is active.
- Merge conflicts stop the run and are reported to you, never resolved silently.

Outside Code Village projects the hook stays silent.

## Records

Everything lives in `.code-village/` in the main repo, which `/village:init` excludes from git locally: the brief, the context report, every interrogation round, the understanding summary, the plan, one card per step, evaluations, the report, `HANDOVER.md`, `qa-log.md` (every question you asked) and `decisions.md` (every gate decision). `state.json` ([schema](templates/state-schema.md)) is what the dashboard will read.

## Develop

```bash
python3 -m unittest discover -s tests -v
claude plugin validate .
```

## License

[MIT](LICENSE)
