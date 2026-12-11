# Village documentation

Village is a Claude Code plugin for **beginners and junior developers**. It helps you finish a real task on an existing codebase *and* understand it: what Claude did, why, and how that part of the code works. It is not built to make you faster. It is built to make you understand.

A small team of agents works like a post office. They take your task, ask about the cases you did not think of, plan, then code, test, review and commit **one small step at a time**. Every decision that matters comes to you as a **letter** you approve, send back or undo. You can ask *how* and *why* at any point, in your own language.

![The shelf of snow globes: one per project](shelf.png)

## Pick your way of working

| | You approve | Village explains | Start with |
|---|---|---|---|
| **Write code + explain** | the questions, the plan, every step, the merge | every step, a tour of the code, a handover with a quiz | `/village:start <what you want built>` |
| **Write code fast** | the plan and the merge | a short handover | `/village:start <what you want built>` |
| **Explain only** | nothing: no code changes | the part, person's work or flow you ask about | `/village:explain <what>` |

You pick one in `/village:init` and switch any time with `/village:mode`. See [Ways of working](ways-of-working.md).

## Where to go next

- New here? [Install](install.md), then the [Quick start](quick-start.md). It takes about five minutes.
- Want Village to build something? [Writing code](writing-code.md) walks through a task from the first question to the merge, and [Letters and your answers](letters.md) shows what you approve and how.
- Want to understand code someone else wrote? [Explain only](explain.md).
- Working with more than one repo? [Several repos](several-repos.md).
- Looking something up? [Commands](commands.md), [Configuration](configuration.md), [Records](records.md), [Safety rules](safety.md).
- Something not working? [Troubleshooting](troubleshooting.md).

## Three promises

- **Nothing happens behind your back.** Every step, patch and merge waits for your approval (in Write code fast: the plan and the merge). A hook enforces the important limits, so they hold even if an agent forgets them. Village never pushes and never opens pull requests.
- **Everything is explained in plain words.** Short sentences, real names and values, a **New words** box for every technical term, and an everyday comparison for every new idea. Any language you like.
- **Your code stays on your machine.** The dashboard is a small local server on `127.0.0.1`. Nothing about your project is sent anywhere except to Claude, as in any Claude Code session.
