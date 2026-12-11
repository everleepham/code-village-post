# Ways of working

Village has three ways of working. You pick one in `/village:init` and switch any time with `/village:mode`. It is stored as `style` in `.code-village/project.json`.

| | Write code + explain | Write code fast | Explain only |
|---|---|---|---|
| `style` | `learn` | `fast` | `explain` |
| Changes code | yes, on a task branch | yes, on a task branch | never |
| Questions before planning | until nothing is vague | at most 3, only if the answer changes what gets built | none |
| Codebase tour | yes | no | the explanation itself |
| You approve | understanding, plan, every step, every patch, merge | plan, merge (and any step that fails) | nothing |
| Explanation per step | a full step card | one line | |
| Handover | full booklet with a quiz | short, no quiz | |
| Usage | full or light | always light | small |

## Write code + explain

The full route, made for learning. Village gives you a tour of the code your task touches before you agree on what to build. Every step comes as a letter with a card: what changed, **where this fits** in the codebase, the tests, the review, and the key lines of the diff. You approve it, ask for changes, undo it, or ask a question at the help desk. At the end, the handover booklet explains the whole change with a diagram and a short quiz.

Choose it when you want to come out of the task understanding the code.

## Write code fast

The same safety, fewer stops. The planner asks only the questions whose answers change what gets built (at most three). If none are needed, it goes straight to the plan, which starts with a 3-line "what I understood".

After you approve the plan, every step is coded, tested, reviewed and committed without a letter. You get one line per step:

```text
Step 2/4 done: reject duplicate refunds · tests 5/5 · a1b2c3d
```

Village stops early and sends you a letter only when a step keeps failing, the review finds a blocker, or a step has to be split. Automatic patch rounds after scoring run the same way. The final letter lists every step and patch commit, and you can ask to undo any of them before you approve the merge. Nothing reaches your feature branch until you do.

Fast always runs in [light mode](#light-mode) to save usage.

## Explain only

Village never changes code. Use:

- `/village:explain <what>` for a part of the code, a person's changes, a pull request, a range of commits or a flow across repos. See [Explain only](explain.md).
- `/village:ask <question>` for any question about the code or the records.

Every repo is read-only and no branch is created.

## Switch

```text
/village:mode            # asks which one
/village:mode fast       # or name it: learn, fast, explain
```

Switching to a writing way when no repo is marked `write` asks which repo Village may change. If a task is running, the new way applies from the next task.

## The Next card

Every Village command that leaves you to act ends with a short card: the version, the way of working, where things stand and the exact command to type next.

```text
Village 0.10.2 · Write code fast · automation
Next:
  1. git switch -c feature/automation dev   (your branch for this work, once)
  2. /village:start <what you want built>
You approve the plan; Village builds and tests every step, then you approve the merge.
Change how Village works: /village:mode
```

`/village:status` shows it at any time, and every new Claude Code session in a Village repo opens with a one-line version of it.

## Light mode

Light mode saves usage behind the scenes; you still get the same letters. Set `"mode": "light"` in `project.json`, or run one task with `/village:start <task> --light` (`--full` does the opposite). In light mode:

- each step runs only the tests of the packages it touched; the full test suites run once before scoring;
- each step's review covers that step and whatever uses what it changed; the review of all steps together runs once before scoring;
- at most 4 questions a round, only on the edge-case groups that matter for this task;
- 2 fix attempts per step and 1 automatic patch round, instead of 3 and 2;
- a shorter tour and handover;
- the planner, reviewer and evaluator run on Sonnet instead of your session's model, where Claude Code allows it;
- Claude waits for your answer to a letter once (about 5 minutes) instead of three times.

## Short messages

In every way of working, Village keeps chat messages to three lines outside letters and the explanations you asked for. It does not list the files it wrote or narrate which agent is working; the dashboard and `/village:status` show that. Every message that waits for you ends with **Next:** and what to do.
