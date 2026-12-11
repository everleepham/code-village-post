# Several repos

A real task often spans more than one repo: a service and the client that calls it, a worker and a shared schema. Village handles them as one project.

## List them once

`/village:init` asks which repos Village may **change** and which it may only **read**. They are stored in `.code-village/project.json` of the repo where you ran it (the *main* repo):

```json
"repos": [
  {"name": "payment-service", "path": ".",                "access": "write", "test_cmd": "go test ./..."},
  {"name": "order-service",   "path": "../order-service", "access": "write", "test_cmd": "pytest -q"},
  {"name": "shared-proto",    "path": "../shared-proto",  "access": "read"}
]
```

- `path` is relative to the main repo (or absolute). The main repo is `"."`.
- **`write`**: agents may change it, on the task branch.
- **`read`**: agents may read it for context, never change it. Even git commands that would change it are refused.
- A repo **not listed** is off limits: the guard refuses writes there (see `scope.block_outside_repos` in [Configuration](configuration.md#scope)).

You can edit the list in `project.json` later. A new repo needs at least `name`, `path` and `access`.

## When Village writes code

- Every `write` repo gets the **same branch names**: your feature branch (`feature/<project>`) and the task branch (`agent/<task-slug>`).
- The tester runs the test suite of every repo a step touched, and records a baseline of every repo before the first step.
- **No collateral damage**, one of the seven scores, checks every user of a changed function, endpoint, config key or schema **in every listed repo**, read-only ones included.
- The final merge happens in every repo Village changed.

## When Village explains

- `/village:explain the part @alice just added` looks for their commits in every listed repo; each repo's diff shows only its own commits.
- `/village:explain the <name> flow` follows the flow through every listed repo and draws one lane per repo. If the flow reaches a repo that is not listed, Village asks for its folder and adds it as read-only.

See [Explain only](explain.md#a-flow-across-several-repos).

## Several projects at once

The plugin is installed once per user, so any repo can have its own Village. To run two projects in parallel, open each one in its own Claude Code window. Each project is its own snow globe on the dashboard.

Two Claude Code sessions on the **same** repo are fine for reading and for `/village:explain` (its read-only lock holds only the session that explains). Do not run two `/village:start` tasks in the same repo at once: they share one task state.
