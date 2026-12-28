# How it works

## The explainer

Village has one agent, the **explainer**. Your main Claude Code session turns your words into a selection of code (a person's commits, a pull request, a range, a folder or a flow), then hands it to the explainer, which reads that code and:

1. draws the **map** of the explained part and what it connects to (for a flow, one lane per repo and numbered steps);
2. draws the **anatomy**: a small parser lists the functions, interfaces and structs and the calls between them, and the explainer keeps the ones that matter and checks each link against the code;
3. writes the **simulation**: one real case, step by step, each step tied to a real call or a real line; if the code stops early, the run stops there and says what is missing;
4. fills the **technology panel** and the notes, writes `explanation.md` in your language, and validates everything.

For **the big picture**, a scanner (`tools/overview.py`) first looks at every repo without a model (parts, imports, entry points, technologies) and drafts the map; the explainer then reads only the files that say what each part is for, names the parts plainly, and picks the flows to explain next.

`/village:ask` uses the same explainer to answer follow-up questions from the code and the explanations.

The definitions are in [`agents/explainer.md`](https://github.com/everleepham/code-village-post/blob/main/agents/explainer.md) and [`skills/explain/SKILL.md`](https://github.com/everleepham/code-village-post/blob/main/skills/explain/SKILL.md).

## The parts of the plugin

```text
.claude-plugin/   the plugin and marketplace manifests
skills/           the /village:… commands: explain, ask, dashboard, init
agents/           the explainer
hooks/            the read-only guard (Python) and the start-of-session checks
server/           the hub behind the dashboard
ui/dashboard/     the dashboard page: the list, the map, the anatomy and the simulation
tools/            command-line tools the explainer uses: explanations, the big picture, the map, the anatomy, setup, the dashboard link
templates/        the plain-language guide and an example project.json
```

Everything is Python standard library and plain JavaScript; there is nothing to install besides Python 3.10+.

## The read-only guard

A `PreToolUse` hook runs before every tool call. While a session is explaining (it holds a lock in `.code-village/explain/locks/`), the hook refuses:

- writing or editing files anywhere but `.code-village/` and temporary folders;
- every git command that would change a repo. Commands that only read are allowed: `log`, `show`, `diff`, `status`, `blame`, `grep`, `ls-files`, `rev-parse`, `fetch`, branch and tag listings, `stash list`, and the like.

Outside an explanation, the hook does nothing. Other Claude Code sessions on the same repo are never affected. If Python is missing or the hook breaks, it never blocks a command; Claude Code shows a warning instead.

## The dashboard and the hub

`/village:dashboard` and `/village:explain` start the **hub** (`server/hub.py`) in the background, shared by all your Claude Code sessions. It serves the dashboard and reads each project's records. It never writes to a repo.

- It listens on `127.0.0.1` only, checks the `Host` header, and needs a per-user token on every request.
- It stops after 8 idle hours, and a newer plugin version replaces it on first use (see [Update](install.md#update)).

## What costs usage

The dashboard costs **no tokens**: the map, the anatomy and the simulation run in your browser. What costs usage is the explainer reading code and writing. A folder or a person's week of work is usually a few minutes; a long flow across several repos reads more.

## Written for beginners

Everything you read follows one [plain-language guide](https://github.com/everleepham/code-village-post/blob/main/templates/plain-language.md): the point first, short sentences, real names and values, a **New words** box for each technical term, and an everyday comparison for each new idea.
