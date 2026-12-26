# Several repos

A real flow often crosses more than one repo: a service and the worker that consumes its messages, an API and the client that calls it. Village handles them as one project.

## List them once

`/village:init` asks which other repos a flow may go through. They are stored in `.code-village/project.json` of the repo where you ran it (the *main* repo):

```json
"repos": [
  {"name": "shop-api",         "path": ".",                   "access": "read"},
  {"name": "inventory-worker", "path": "../inventory-worker", "access": "read"},
  {"name": "warehouse-sync",   "path": "../warehouse-sync",   "access": "read"}
]
```

- `path` is relative to the main repo (or absolute). The main repo is `"."`.
- Every repo is read-only: Village never changes any of them.

You can also edit the list by hand. A new repo needs `name`, `path` and `access`.

## What it changes

- `/village:explain the <name> flow` follows the flow through every listed repo and draws **one lane per repo**, with the steps numbered in the order they happen. If the flow reaches a repo that is not listed, Village asks for its folder and adds it.
- `/village:explain the part @alice just added` looks for their commits in every listed repo; each repo's diff shows only its own commits.
- The anatomy and the simulation work across repos too: a message published in one repo and consumed in another is one step of the simulation, with the code of each side.

![A flow across three repos, one lane per repo](explain-flow.png)

See [A flow across several repos](explain.md#a-flow-across-several-repos).

## Several projects at once

The plugin is installed once per user, so any repo can have its own Village. Each project is its own card on the dashboard.

Two Claude Code sessions on the **same** repo are fine: the read-only lock holds only the session that explains, and another session can keep writing code there as usual.
