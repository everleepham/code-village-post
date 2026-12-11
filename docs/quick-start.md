# Quick start

Five minutes from install to your first letter. You need Village [installed](install.md).

## 1. Open Claude Code in your repo

```bash
cd path/to/your-repo
claude
```

## 2. Set up Village

```text
/village:init
```

It first asks **how you want to work**:

- **Write code + explain**: Village builds the task in small steps and explains each one; you approve every step. Best for learning a codebase.
- **Write code fast**: you approve the plan and the final merge; the steps in between run on their own.
- **Explain only**: Village never changes code. It explains a part of the code, someone's changes, or a flow across repos.

Then it asks at most four short questions, each with a suggested answer you can accept: which repos it may change and which it may only read, how to run the tests, which branch to start from, and the explanation language. Everything else takes a sensible default.

It ends with a **Next** card that says exactly what to type:

```text
Village 0.10.2 · Write code + explain · shop-api
Next:
  1. /village:start <what you want built>
     e.g. /village:start add a retry when the stock API times out
Village asks a few questions and shows a plan, then builds in small steps you approve.
Change how Village works: /village:mode
```

`/village:init` creates `.code-village/` in your repo for its records, and keeps it out of git on your machine only (through `.git/info/exclude`, so your `.gitignore` is unchanged). In the writing ways it also creates your feature branch, for example `feature/shop-api`.

> Only want explanations? You can skip `/village:init`: `/village:explain` sets the repo up for explaining by itself.

## 3a. Build something

```text
/village:start add a retry when the stock API times out
```

What happens next:

1. Village reads the code and, in Write code + explain, gives you a short **tour** of the parts your task touches.
2. The planner asks about edge cases ("What should happen when the API is down for a minute?"). Each question has a suggested answer; accept it or write your own.
3. You get the **plan**: two approaches compared, small steps, and a test plan. Approve it, change it, or press **My idea** to suggest your own approach.
4. Village codes, tests, reviews and commits each step. In Write code + explain you approve each step; in Write code fast they run on their own.
5. A judge scores the work; anything below 9/10 gets an automatic patch.
6. You read the handover and approve the merge into your feature branch. Village never pushes: that stays your call.

Every decision arrives as a letter. See [Letters and your answers](letters.md).

## 3b. Understand something

```text
/village:explain the part @alice just added
/village:explain the checkout flow
/village:explain src/payments
```

Village finds the code, draws a map with that part highlighted, and writes an explanation. The dashboard link opens the map with a panel on the technology behind it. See [Explain only](explain.md).

## 4. Open the dashboard

```text
/village:dashboard
```

It prints a private link to your browser dashboard: a snow globe per project, letters to stamp, the code map. Everything also works in the chat if you prefer. See [The dashboard](dashboard.md).

## Lost?

```text
/village:status
```

It says what Village is doing and what to type next. Each new Claude Code session in a Village repo also starts with a one-line reminder.
