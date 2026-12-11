# Safety rules

The important limits are not just asked of the agents: a **hook** enforces them before every shell command and every file write in a Village project, so they hold even when an agent forgets. Outside Village projects the hook stays silent.

## Always refused

- Creating or merging **pull requests and merge requests**: `gh pr create`, `glab mr create`, and the pull request APIs.

## Needs your OK

With `"git": {"restricted_mode": "ask"}` (the default), Claude Code asks you before these. With `"deny"` they are refused outright.

- `git push`;
- `rebase`, `commit --amend`, `reset` to another commit;
- deleting or force-moving branches and tags;
- `clean -f`, discarding changes, dropping stashes;
- merging into a **protected branch** (`protected_branches` in [Configuration](configuration.md#branches)).

## Who may write where

| Who | May write |
|---|---|
| everyone | only in repos marked `write`, and in `.code-village/`. Repos marked `read` and anything unlisted are refused (temporary folders excepted) |
| coder | code, never tests |
| tester | only files matching `test_globs` |
| context, planner, reviewer, evaluator, explainer | only their reports under `.code-village/` |
| the Postmaster (your main session) during a task | only records under `.code-village/`: it must delegate code changes |
| a session running `/village:explain` | only `.code-village/`, and no git command that changes a repo, until the explanation finishes. Other sessions are not affected |

## Commit messages

Commits follow Conventional Commits, `<type>(<scope>): <summary>`, for example:

```text
feat(refunds): reject duplicate refunds
fix(stock): stop retrying after the third timeout
```

Other subjects are refused and the agent rewrites them. If your team uses another convention, set `"git": {"commit_convention": "none"}`.

## Merge conflicts

A conflict is never resolved silently. Village aborts the merge, stops, and tells you which files conflict.

## What Village never does

- Push. Getting the work to a remote, and opening a pull request, stay your call.
- Rewrite history on your branches: undoing a step uses `git revert`, which adds a commit.
- Show secret files (`.env`, keys, credentials) on the dashboard.

## If Python is missing or broken

The hook runs on Python. Village is built to **fail safe**:

- Python too old (below 3.10), or the guard cannot load: the hook asks you before **every** command and file change, with the reason, until it runs again.
- An unexpected error inside the guard: risky git commands still need your OK.
- Python missing entirely: Claude Code cannot run the hook at all, so it warns you at start-up and `/village:init` refuses to continue. [Install Python](install.md#what-you-need) and restart Claude Code.

The guard's code is in [`hooks/`](https://github.com/everleepham/code-village-post/tree/main/hooks), with its tests in `tests/test_guard.py`.
