# Letters and your answers

Every decision that matters arrives as a **letter**: a short card that says what is being decided, with the record files behind it. Village stops and waits until you answer. It never treats silence or a timeout as a yes.

## Where letters arrive

- **On the dashboard** (`/village:dashboard`): the letter lands on your desk in the post office. Stamp it there.
- **In the chat**: the same letter is shown in Claude Code, with the choices as buttons or a numbered list.

You can always answer in either place. If you stamp on the dashboard while Claude is not waiting any more, send any message in the chat (for example `go`) and it picks up your stamp.

## The letters

| Letter | When | Your choices |
|---|---|---|
| **Questions** | each round of edge-case questions | answer each question, or leave it empty to accept the suggested default |
| **G1 · Understanding** | after the questions (Write code + explain) | approve, or correct it |
| **G2 · Plan and tests** | before any code | approve, request changes, **My idea** |
| **Split** | a step turned out too big | approve the split, or change it |
| **G3 · Step** | after each step (Write code + explain; in Write code fast only when a step fails) | approve, request changes, revert, ask |
| **G3-P · Patch** | after each automatic patch | approve, request changes, revert, ask |
| **G4 · Merge** | at the end | merge, request changes, stop |

In [Write code fast](ways-of-working.md#write-code-fast) you get only the plan and the merge letters, unless something goes wrong.

## What each answer does

- **Approve** (**Merge** on the last letter): carry on. On the last letter it merges the task branch into your feature branch, locally.
- **Request changes**: write what you want different. Village redoes that part (a new plan, a fix commit, a patch round) and shows you the same letter again.
- **Revert**: the step's commits are undone with `git revert` (history is kept). Then choose: redo the step with new instructions, skip it, or stop.
- **My idea** (plan letter): describe your own approach and the planner reviews it. See [My idea](writing-code.md#my-idea).
- **Stop** (last letter): leave the work on the task branch without merging.
- **Ask**: a question at the help desk. The answer appears under the letter, and the letter stays open.

Every decision is written to `.code-village/decisions.md` with your words, and every question to `qa-log.md`.

## The help desk

On any letter, or at any time with `/village:ask <question>`, ask *how* or *why*:

```text
/village:ask why is the retry limit 3 and not 5?
/village:ask what does context.WithTimeout do here?
```

The **explainer** answers in your explanation language, from the diff and the records, never from guesses. It quotes the files and lines it used.

## Waiting costs usage

The dashboard itself costs no tokens. Waiting does: while a letter is on your desk, Claude checks for your stamp every 5 minutes, and every check re-reads the conversation. So Claude waits at most about 15 minutes (5 in light mode), then says:

```text
Your letter is still on your desk. Stamp it on the dashboard, then send any message here (for example: go), or answer here directly.
```

Nothing is lost. Answer whenever you are ready.

## Lessons from your answers

When you request changes or revert, Village turns the reason into a general lesson in `.code-village/lessons.md`, so the same mistake is not repeated. The next letter tells you about new lessons, so you can veto one. See [Commands](commands.md#villagelessons).
