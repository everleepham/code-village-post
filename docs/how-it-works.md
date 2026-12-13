# How it works

## The agents

Village is a team of seven agents and a Postmaster. Each agent has one job and only the rights that job needs.

| Agent | Writes | Job |
|---|---|---|
| **context** | reports | the sorting clerk: reads the brief and every listed repo, draws the code map |
| **planner** | reports | asks the hard "what happens when…?" questions, compares approaches, plans steps and tests, reviews your ideas |
| **coder** | code only | writes one step under the line limit; never writes tests, never commits |
| **tester** | tests only | writes the approved tests and runs the test suites, against a baseline |
| **reviewer** | reports | reviews each step, then all steps together, for bugs, security holes and drift |
| **evaluator** | reports | writes the report card from the existing evidence, and the problem report when needed |
| **explainer** | reports | answers your questions, writes the tour, the handover and explanations of code, in your language |

The **Postmaster** is your main Claude Code session. It delegates to the agents, keeps the records in `.code-village/`, commits approved steps and runs the letters. During a task it cannot edit code itself; the guard makes sure of that.

The definitions are in [`agents/`](https://github.com/everleepham/code-village-post/tree/main/agents), and the Postmaster's route in [`skills/start/SKILL.md`](https://github.com/everleepham/code-village-post/blob/main/skills/start/SKILL.md).

## The parts of the plugin

```text
.claude-plugin/   the plugin and marketplace manifests
skills/           the /village:… commands
agents/           the seven agents
hooks/            the safety guard (Python) and the start-of-session checks
server/           the MCP server Claude talks to, and the hub behind the dashboard
ui/dashboard/     the dashboard pages: 3D globes, paper view, code map
tools/            small command-line tools the agents use: the code map, the anatomy, explanations, quality checks…
templates/        the checklists, rubric, card and handover outlines the agents follow
```

Everything is Python standard library and plain JavaScript; there is nothing to install besides Python 3.10+.

## The dashboard and the hub

The plugin ships a small **MCP server** (`server/mcp_server.py`) that Claude uses to open letters and wait for your answer. On first use it starts the **hub** (`server/hub.py`) in the background, shared by all your Claude Code sessions. The hub serves the dashboard, keeps the open letters, and reads each project's records.

- It listens on `127.0.0.1` only, checks the `Host` header, and needs a per-user token on every request.
- It stops after 8 idle hours, and a newer plugin version replaces it on first use (see [Update](install.md#update)).

## What costs usage

The dashboard costs **no tokens**: the 3D globes, the paper view and the code map run in your browser. What costs usage is the agents' work, and **waiting**: while a letter is on your desk, Claude checks for your answer every 5 minutes, and each check re-reads the conversation. So Claude stops waiting after about 15 minutes (5 in light mode) and picks up your answer when you next write. See [Waiting costs usage](letters.md#waiting-costs-usage).

To spend less, use [light mode](ways-of-working.md#light-mode) or Write code fast.

## Light on context

Agents write their full reports to `.code-village/reports/…` and hand the Postmaster only a status line and a ten-line summary. The Postmaster passes file paths instead of file contents, and after every approved step writes a short progress note to `state.json`. So `/compact` or `/village:start --resume` never loses the thread. Every three approved steps, Village reminds you that `/compact` is safe.

## Written for beginners

Everything you read follows one [plain-language guide](https://github.com/everleepham/code-village-post/blob/main/templates/plain-language.md): the point first, short sentences, real names and values, a **New words** box for each technical term, and an everyday comparison for each new idea. Chat messages stay at three lines; the details are in the letters and the records.
