# Writing code

This page follows one task from the first question to the merge, in **Write code + explain**. [Write code fast](ways-of-working.md#write-code-fast) takes the same route with fewer stops.

```text
/village:start add a retry when the stock API times out
/village:start docs/briefs/refunds.md          # or a file with the task
```

## Before it starts

Village checks that every repo it may change is clean (your `.code-village/` folder does not count) and on your feature branch. It then creates a **task branch**, `agent/<task-slug>`, for example `agent/stock-api-retry`. All the work happens there; your feature branch only changes when you approve the merge at the very end.

## The route

| # | Phase | Who | What you get | Your letter |
|---|---|---|---|---|
| 1 | Context | context, explainer | a map of the code the task touches, and a plain-language tour of how it works today | |
| 2 | Questions | planner | edge-case questions, each with a suggested answer | **Questions**, then **G1** "Is this exactly what you want?" |
| 3 | Plan | planner | two approaches compared, small steps, a test plan | **G2** approve, change, pick the other approach, or **My idea** |
| 4 | Steps | coder → tester → reviewer | one small step coded, tested, reviewed and committed | **G3** after every step |
| 5 | Judging | evaluator | a report card on 7 criteria; automatic patches below 9/10 | **G3-P** after every patch |
| 6 | Handover | explainer | `HANDOVER.md` in your language, with a diagram and a quiz | |
| 7 | Merge | Postmaster | the task branch merged into your feature branch | **G4** Merge |

### 1. Context

The **context** agent reads every repo listed in `project.json`: its structure, conventions, tests, the places your task will touch, and the risks. It draws those parts on the [code map](dashboard.md#the-code-map). The **explainer** turns the report into a **codebase tour** in your language: what each part does and how a request flows through them today, so you understand the ground before agreeing on what to build.

### 2. Questions

The **planner** walks a fixed [edge-case checklist](https://github.com/everleepham/code-village-post/blob/main/templates/edge-case-checklist.md) in nine groups: inputs, failing dependencies, state and repeat calls, concurrency, security and permissions, compatibility, scale and performance, environment and configuration, observability. It asks at most 6 questions a round (4 in light mode), each with **why it matters** and a **suggested default**. Answer each one, or leave it empty to accept the default. Rounds continue until nothing is vague.

Then comes the first real letter, **G1 · Understanding**: the tour, and the rules and edge cases as the planner understood them. Approve it, or correct it and the planner asks follow-ups.

### 3. Plan

The plan letter, **G2**, starts with **two real approaches** side by side (how each works, what it is good at, what it costs) and a recommendation. Below: the steps, each at most 100 changed lines (`max_lines_per_step`), and a **test plan** that covers every rule and edge case you agreed on.

You can:

- **Approve** it;
- **Request changes**: add or remove tests, reshape steps, or write "use approach B";
- press **My idea** and describe how *you* would build it.

#### My idea

The planner reviews your idea like a senior colleague would: how it understood it, its **strengths**, its **weaknesses** with concrete cases, whether it is **feasible** here (or what would have to change), and how it compares with the recommended approach. You can then choose your idea and the plan is rebuilt around it, keep the recommendation, or send another idea.

When a weakness comes from a coding rule you may not know yet (for example "check the idempotency key before any money moves"), the planner explains it under **Rules worth remembering** and saves it to `.code-village/learning.jsonl`. `/village:lessons` lists them under **Rules you picked up**.

### 4. Steps

For each step:

1. The **coder** writes the code for that step only, under the line limit. It never writes tests and never commits.
2. The **tester** writes the approved tests for the step and runs the test suite of every repo the step touched. Before the first step it records a **baseline**: which tests were green before the task.
3. The **reviewer** reviews the step, then the step together with all earlier steps, for bugs, security holes and drift from the plan.
4. If a test fails or the review finds a problem, the coder fixes it, up to 3 times (2 in light mode).
5. The Postmaster commits it, for example `feat(stock): retry the stock API on timeouts`, with a `Village-Step: 2` footer.

Then the step letter, **G3**, with the **step card**: *In short*, *Where this fits*, *What changed*, *Why this way*, *New words*, *Tests*, *Review findings*, *Open concerns*, and the key lines of the diff. You can:

- **Approve**: on to the next step;
- **Request changes**: describe what to change; it goes through the coder, tester and reviewer again, as a `fix(...)` commit;
- **Revert**: the step's commits are reverted; then you choose to redo it with new instructions, skip it, or stop;
- **Ask**: the help desk answers about this step, and the same letter comes back.

If a step turns out bigger than the limit, the coder asks for a **split** and you approve how it is cut.

### 5. Judging

The **evaluator** writes a **report card** with seven criteria, each scored 0 to 10 with a [rubric](https://github.com/everleepham/code-village-post/blob/main/templates/rubric.md), from the evidence the tests and reviews already produced. Each score comes with one plain sentence on what it means for you.

| Criterion | It asks |
|---|---|
| Fit to the brief | Does it do exactly what you agreed, all the edge cases included? |
| Security | Can it be abused, leak data, or break under bad input? |
| Readability | Can the next person follow it? |
| Reusability and extensibility | Can it grow without rewrites? |
| Clear and simple flow | Is the path through the code easy to see? |
| Practicality | Does it fit how the project already works? |
| No collateral damage | Is every test that was green before still green, and is every user of anything changed, in every listed repo, updated or still compatible? |

Any score under the threshold (9, `score_threshold`) starts an **automatic patch round**: code → test → review, at most 2 rounds (1 in light mode). Every patch comes to you as a **PATCH** letter (**G3-P**) before it can reach the merge, handled like a step letter. If scores stay low, the evaluator writes a short report with severities.

### 6. Handover

The explainer writes `HANDOVER.md` in your explanation language: a 5-line summary, the context, the architecture of the change with a diagram, each step and why, key decisions, how to run and test it, the scores, remaining risks, and a 5-question self-check quiz (short version in light mode, no quiz in Write code fast).

### 7. Merge

The last letter, **G4**, shows the report card, every step and patch commit, and the path to the handover. **Merge** (approve) merges `agent/<task-slug>` into your feature branch with `--no-ff`, in every repo Village changed, on your machine only. **Request changes** runs one more patch round. **Stop** leaves everything as it is.

A merge conflict is never resolved silently: Village aborts the merge, stops, and tells you which files conflict.

Pushing and opening a pull request stay your job. Village never does either.

## Pause, resume, stop

- **Pause:** `/village:stop [reason]` closes the open letter, keeps every record, branch and commit, and lets Claude edit code normally again.
- **Resume:** `/village:start --resume` continues from where it stopped, using the progress note Village writes after every approved step. It also works after `/compact` or a restart.
- **Where is it?** `/village:status`.

## The team gets better over time

- **Project rules.** `.code-village/rules.md` (plus any team conventions files you list in `rules_files`) holds the rules your reviewers enforce. Every agent reads it before it starts.
- **Lessons learned.** Each time you request changes or revert, each serious finding the reviewer catches, and each low score becomes one general sentence in `.code-village/lessons.md`, for example `L12 · seen ×2 — Validate the Idempotency-Key length before using it as a cache key`. Every agent reads it, so the same mistake is not made in the next step or the next task. New lessons are announced on the letter so you can veto them. `/village:lessons promote L12` turns one into a permanent rule.
- **Language packs.** For Go and Python, the coder, tester and reviewer follow [language checklists](https://github.com/everleepham/code-village-post/tree/main/templates/lang): error wrapping, contexts and goroutine leaks, `-race`; mutable defaults, timeouts, unsafe deserialization.
- **Quality checks.** The reviewer runs a scan on every step for secrets in the diff, plus whichever of `gofmt`, `go vet`, `staticcheck`, `gosec`, `ruff`, `bandit` and `mypy` are installed. A secret is always a blocker. Nothing is fixed automatically; missing tools are skipped.
