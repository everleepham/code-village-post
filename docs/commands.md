# Commands

Every command is typed in Claude Code. Arguments in `<angle brackets>` are required, `[square brackets]` optional.

| Command | What it does |
|---|---|
| [`/village:init`](#villageinit) | set up Village in this repo |
| [`/village:mode`](#villagemode) | switch the way of working |
| [`/village:start`](#villagestart) | build something |
| [`/village:explain`](#villageexplain) | explain code without changing it |
| [`/village:ask`](#villageask) | ask the explainer a question |
| [`/village:status`](#villagestatus) | where things stand, and what to type next |
| [`/village:dashboard`](#villagedashboard) | open the dashboard |
| [`/village:stop`](#villagestop) | pause or abandon a task |
| [`/village:lessons`](#villagelessons) | what the team has learned |

## `/village:init`

```text
/village:init [project-name]
```

Sets up Village in the current git repo. Asks how you want to work (Write code + explain, Write code fast, Explain only), then at most four questions with suggested answers. Creates `.code-village/` (kept out of git locally), and in the writing ways your feature branch. Ends with the Next card.

Run it again to change the setup: it offers to switch the way of working, start over, or keep the current setup. See [Quick start](quick-start.md#2-set-up-village).

## `/village:mode`

```text
/village:mode [learn | fast | explain]
```

Switches the [way of working](ways-of-working.md). Without an argument it asks. Switching to a writing way when no repo may be changed asks which one may. A running task keeps its way of working; the new one applies from the next task.

## `/village:start`

```text
/village:start <what you want built> [--light | --full]
/village:start <path to a brief file>
/village:start --resume
```

Runs the whole route: context, questions, plan, steps, judging, handover, merge. See [Writing code](writing-code.md).

- `--light` / `--full`: [light mode](ways-of-working.md#light-mode) for this task only, whatever `project.json` says.
- `--resume`: continue a paused or interrupted task where it stopped.

Not available in Explain only.

## `/village:explain`

```text
/village:explain <what>
/village:explain simulate [slug]
/village:explain list
```

Explains a part of the code without changing it: someone's recent work (`the part @alice just added`), a pull request (`PR #123`), a range (`v1.2..HEAD`), a folder (`src/payments`), an idea (`how retries work`) or a flow (`the checkout flow`). Works without `/village:init`. `simulate [slug]` adds the anatomy and a [simulation](dashboard.md#simulate) to an explanation made before they existed (the newest one without a slug). See [Explain only](explain.md).

## `/village:ask`

```text
/village:ask <your question>
```

Asks the explainer about the code, the task or the records. It answers in your explanation language, from the diff and the records, and cites what it used. Every question and answer goes to `.code-village/qa-log.md`.

## `/village:status`

```text
/village:status
```

Shows the task, the phase and step, the open letter, what each agent is doing and the latest activity, then the Next card. Changes nothing.

## `/village:dashboard`

```text
/village:dashboard
```

Starts the local hub if needed and prints the private link to the [dashboard](dashboard.md).

## `/village:stop`

```text
/village:stop [reason]
```

Pauses or abandons the current task. Keeps every record, branch and commit, closes the open letter, and lets Claude edit code normally again. Continue later with `/village:start --resume`.

## `/village:lessons`

```text
/village:lessons [list]
/village:lessons remove L<n>
/village:lessons edit L<n> <new text>
/village:lessons promote L<n>
```

- `list` (default): the lessons in `.code-village/lessons.md`, most seen first, then **Rules you picked up**: the coding rules saved from your own ideas at the plan letter.
- `remove`, `edit`: curate one lesson.
- `promote`: move a lesson into your project rules (`.code-village/rules.md`), so every agent follows it always.
