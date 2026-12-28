---
description: Explain a part of the codebase without changing anything - the big picture of the whole codebase, what someone just added, a pull request, a range of commits, a folder, or a flow across repos - with its own code map (that part in colour, connected to the rest), an anatomy of its functions, interfaces and structs, a simulation of one case running through them, and a panel on the technology behind it. Read-only.
argument-hint: "<what to explain, e.g. the big picture | the part @alice just added | PR #123 | v1.2..HEAD | src/payments | the checkout flow> | simulate [slug] | list"
disable-model-invocation: true
---

# /village:explain

Request: `$ARGUMENTS`. No arguments or `list` → run `python3 "${CLAUDE_PLUGIN_ROOT}/tools/explain.py" list` and stop.

**`simulate <slug>`** (or `simulate` alone, or "add a simulation"): add the anatomy and a simulation to an explanation that exists, without redoing it. `E="${CLAUDE_PLUGIN_ROOT}/tools/explain.py"`. Slug missing → `python3 "$E" latest`. Then `python3 "$E" lock <slug> --session "${CLAUDE_SESSION_ID}"`, delegate to **village:explainer** with `MODE: explain`, `ONLY: simulate`, the slug and the explanation language, then `python3 "$E" finish <slug>`. Reply in two lines: what the simulation plays (its title and number of steps, and where it stops if the code stops early), and "Open the explanation on the dashboard, press **Anatomy**, then **▶ Simulate**" with the link from `python3 "${CLAUDE_PLUGIN_ROOT}/tools/dashboard.py" --explain <slug>`. Stop there.

This command **never changes code**. While it runs, the guard blocks, in this session only, every write outside `.code-village/` and every git command that changes a repo. Everything here is in plain language (`${CLAUDE_PLUGIN_ROOT}/templates/plain-language.md`) and in the explanation language (`language.explain` in `.code-village/project.json`, English if missing). If `.code-village/project.json` is missing, do not send the human to `/village:init`: run `python3 "${CLAUDE_PLUGIN_ROOT}/tools/next_steps.py" setup --language "<the language the human wrote the request in, e.g. English or Tiếng Việt>"`. It sets this repo up, read-only, and keeps the folder out of git. Say it in one line and go on.

**Be short in the chat.** One line when the selection is found, nothing while the explainer works, and the result in step 4. No lists of files you wrote.

Tools: `E="${CLAUDE_PLUGIN_ROOT}/tools/explain.py"`, `M="${CLAUDE_PLUGIN_ROOT}/tools/map.py"`.

## 1. Start
Pick a short slug from the request (`alice-dlq`, `pr-123`, `payments-module`), then:
`python3 "$E" start <slug> --request "<the human's words>" --session "${CLAUDE_SESSION_ID}"`

Only this Claude Code session becomes read-only; other sessions on the same repo keep working.

## 2. Find what to explain
Turn the request into a selection and record it with `python3 "$E" select <slug> …`:
- **The big picture** ("overview", "the whole repo", "the big picture", "where do I start", "how is this codebase organised"): slug `overview` (or `overview-<date>` if one exists and the human wants a new one), then `python3 "$E" select <slug> --overview`. It covers every repo in `project.json` as the code is today. Tell the human in one line which repos it covers, and that a listed repo can be added with `/village:init`.
- **A person** (`@login` or a name): `--author <login or name>`. "Just added", "recently", "this week" → also `--since "30 days ago"` (or the period they said). If nothing matches the login, look up their name with `gh api users/<login> --jq .name` and try the name. If two people could match, ask which one.
- **A pull request** (`PR #123`): `git fetch origin pull/123/head:refs/village/pr-123`, then `--pr 123`.
- **A range** (`v1.2..HEAD`, `main..feature-x`): `--range A..B`.
- **A place or an idea** (`src/payments`, "how retries work"): find the folders or files with Grep/Glob and pass each with `--path`. No commits are needed: the explanation covers the code as it is today.
- **A flow** ("the sync inventory flow", "how an order reaches the warehouse", "what happens after login"), above all one that may cross repos: `python3 "$E" select <slug> --flow "<short name, e.g. sync inventory>"`. Do not trace it yourself: the explainer follows it through every listed repo and adds each repo's files.
- **Several repos** in `project.json`: for a person, add `--all-repos` (each repo where they have commits gets its own part) unless they named one repo (`--repo <name>`). For a pull request, fetch it in its own repo (`git -C <repo path> fetch origin pull/N/head:refs/village/pr-N`) and add `--repo <name>`. A part from another repo can be added later with `--add --repo <name>`.

Tell the human the selection in a line per repo (for example "shop-api: 3 commits by Alice Nguyen, 4 files, +120 −8"), or for a flow "Tracing the sync inventory flow across shop-api, inventory-worker and warehouse-sync". If nothing matches, say why and ask how to find it; do not guess. If the flow clearly continues into a repo that is not in `project.json`, ask for its folder and add it with `python3 "${CLAUDE_PLUGIN_ROOT}/tools/next_steps.py" add-repo <folder name> <folder>`, then go on.

## 3. Explain
Delegate to `village:explainer` with `MODE: explain`, the slug, the selection line, the explanation language, and the record paths. It draws the map and the anatomy, writes the simulation, fills the technology panel, writes the node notes and `explanation.md`, and runs `python3 "$E" validate <slug>`.

## 4. Show
1. In the chat: the explanation's **In short** section (for the big picture, also its **Explain next** list, each as a `/village:explain the <name> flow` command), then the map as Mermaid: `python3 "$M" --map .code-village/explain/<slug>/map.json mermaid`, then one line on the technology panel ("This code is about <topic>; it uses <features>").
2. The dashboard: run `python3 "${CLAUDE_PLUGIN_ROOT}/tools/dashboard.py" --explain <slug>` and give the link exactly as printed (and any note under it), so it opens on the split screen: the explanation and code on the left, the map on the right (their parts in colour), and the technology panel in the top corner. Add: "Press **Anatomy** to see the functions, interfaces and structs inside, and how they call each other, then **Simulate** to watch one case run through them step by step."
3. `python3 "$E" finish <slug>`: read-only mode ends.
4. End with one line: "Ask about any part: /village:ask <question> · explain something else: /village:explain <what>".

The human can ask follow-up questions in the chat or with `/village:ask`; answer from `.code-village/explain/<slug>/` and the code, through the explainer, and log them in `.code-village/qa-log.md`.
