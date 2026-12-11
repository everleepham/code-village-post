# Village

*Your code, raised by a village.* · [Website](https://everleepham.github.io/code-village-post/)

A Claude Code plugin for **beginners and junior developers** who want to finish a real task on an existing codebase *and* come out understanding it: what Claude did, why, and how that part of the codebase works.

A small post office of agents takes your task, asks about edge cases until it understands, then codes, tests, reviews and commits **one small step at a time**. After each step it waits for your approval, and you can ask *how* and *why* at any point. At the end a judge scores the work, a handover booklet explains it, and your approval merges it into your feature branch. It never pushes.

![The shelf of snow globes](docs/shelf.png)

## Install

```text
/plugin marketplace add everleepham/code-village-post
/plugin install village@code-village-post
```

Needs Python 3.10+, runnable as `python3`. No other dependencies.

Explanations (answers to your questions and the handover) are in English by default. `/village:init` asks which language you want, and any language works: set `"language": {"explain": "Tiếng Việt"}` in `.code-village/project.json` to change it later. The agents always work in English among themselves.

## Use

Run `/village:init` once in your repo. It asks **how you want to work**, then only what that needs, and ends with the exact command to type next:

| Way of working | What you approve | Next command |
|---|---|---|
| **Write code + explain** | every question round, the plan, every step, the merge | `/village:start <what you want built>` |
| **Write code fast** | the plan and the merge; the steps in between run without stopping | `/village:start <what you want built>` |
| **Explain only** | nothing: Village never changes code | `/village:explain <what>` |

Switch any time with `/village:mode`. Lost? `/village:status` says where things stand and what to type next, and every new Claude Code session opens with a one-line reminder. `/village:explain` works even without `/village:init`: it sets itself up for explaining only.

```text
/village:init                 # once per project: pick a way of working
/village:mode                 # switch: write code + explain, write code fast, explain only
/village:start <task>         # run the whole route (--light to save usage, --resume to continue)
/village:status               # where is everyone?
/village:ask <question>       # ask the explainer, in your language
/village:explain <what>       # explain without coding: "the part @alice just added", "PR #12", "the sync inventory flow"
/village:dashboard            # open the post office in your browser
/village:stop                 # pause the run
/village:lessons              # what the team has learned
```

## How a task runs

1. **Context**: reads every listed repo, draws a map of the parts the task touches, and gives you a plain-language tour of how they work today.
2. **Questions**: the planner asks about edge cases until nothing is vague. *You approve.*
3. **Plan**: two approaches compared, then steps of at most 100 lines and a test plan. *You approve, pick the other approach, add or remove tests, or propose your own idea: the planner tells you its strengths, weaknesses and whether it works here.*
4. **Steps**: code → tests → review → commit, one step at a time. *You approve, return, revert or ask.*
5. **Judging**: a report card on 7 criteria, each must reach 9/10, including **no collateral damage**. Up to 2 automatic patch rounds, each one shown to you as a letter. *You approve each patch.*
6. **Handover**: `HANDOVER.md` in your language, with a diagram and a quiz.
7. **Merge**: *your approval* merges the task branch into your feature branch.

## Dashboard

Snow globes, one per project, each with an origami post office inside (a flat paper view is one click away). Stamp letters, answer questions and ask the help desk there. **Code map** shows your code beside a small network of the parts the task touches: red is new, a red outline is changed, dashed is planned. Everything also works in the chat.

![The code map: a diff on the left, the parts the task touches on the right](docs/code-map.png)

## Safety

A hook enforces these rules, so they hold even if an agent forgets them:

- Never opens pull or merge requests.
- Asks you before `push`, rebase, amend, reset, or deleting branches.
- Writes only to repos marked `write`. The coder never writes tests and the tester writes only tests.
- Commit messages follow `type(scope): summary`.
- Merge conflicts stop the run and are reported to you.

## Learn more

- [Documentation](https://everleepham.github.io/code-village-post/docs/) (also readable here in [`docs/`](docs/README.md)): install, quick start, ways of working, writing code, explain only, dashboard, several repos, commands, configuration, safety, troubleshooting
- [Acceptance test](docs/TESTING.md) and a [demo project](examples/refund-demo)
- [Dashboard and hub API](ui/README.md)

## Develop

```bash
python3 -m unittest discover -s tests -v   # the browser test runs if Playwright is installed
claude plugin validate .
```

## License

[MIT](LICENSE)
