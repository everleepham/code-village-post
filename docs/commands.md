# Commands

Every command is typed in Claude Code. Arguments in `<angle brackets>` are required, `[square brackets]` optional.

| Command | What it does |
|---|---|
| [`/village:explain`](#villageexplain) | explain a part of the code |
| [`/village:ask`](#villageask) | ask a follow-up question |
| [`/village:dashboard`](#villagedashboard) | open the dashboard |
| [`/village:init`](#villageinit) | list other repos, pick the language |

## `/village:explain`

```text
/village:explain <what>
/village:explain simulate [slug]
/village:explain list
```

Explains a part of the code without changing it: the big picture of the whole codebase (`the big picture`), someone's recent work (`the part @alice just added`), a pull request (`PR #123`), a range (`v1.2..HEAD`), a folder (`src/payments`), an idea (`how retries work`) or a flow (`the checkout flow`). Works in any git repo: the first time, it sets Village up without questions.

- `simulate [slug]` adds the anatomy and a [simulation](dashboard.md#simulate) to an explanation made before they existed (the newest one without a slug).
- `list` shows the explanations made before.

See [Explaining code](explain.md).

## `/village:ask`

```text
/village:ask <your question>
```

Asks the explainer about the code. It answers in your explanation language, from the code and the explanations you already have, and cites the lines it used as `repo/path:line`. Every question and answer goes to `.code-village/qa-log.md`.

## `/village:dashboard`

```text
/village:dashboard
```

Starts the local hub if needed and prints the private link to the [dashboard](dashboard.md): every explanation, with its map, anatomy and simulation.

## `/village:init`

```text
/village:init [project-name]
```

Optional. Sets up Village in the current git repo and asks two things: which **other repos** a flow may go through (each added read-only), and the **explanation language**. Then it shows the Next card. Without it, `/village:explain` sets up the current repo alone, in English.

Run it again to add repos or change the language; your explanations are kept.
