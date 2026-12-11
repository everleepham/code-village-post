# Configuration

Everything is in `.code-village/project.json` in your main repo. `/village:init` writes it; you can edit it by hand at any time. Changes apply from the next command.

## A full example

```json
{
  "project": "payment-refund",
  "style": "learn",
  "feature_branch": "feature/payment-refund",
  "base_branch": "main",
  "protected_branches": ["main", "master", "develop", "release/*"],
  "rules_files": [".code-village/rules.md", "docs/CONVENTIONS.md"],
  "repos": [
    {
      "name": "payment-service",
      "path": ".",
      "access": "write",
      "language": "go",
      "test_cmd": "go test ./...",
      "test_globs": ["**/*_test.go", "**/testdata/**"]
    },
    {"name": "shared-proto", "path": "../shared-proto", "access": "read"}
  ],
  "mode": "full",
  "limits": {
    "max_lines_per_step": 100,
    "max_fix_attempts": 3,
    "max_patch_rounds": 2,
    "score_threshold": 9
  },
  "git": {"restricted_mode": "ask", "commit_convention": "conventional"},
  "scope": {"block_outside_repos": true},
  "language": {"work": "en", "explain": "English"}
}
```

## The keys

### Project

| Key | Default | Meaning |
|---|---|---|
| `project` | the folder name | the project's name, shown on the dashboard |
| `style` | `learn` | the [way of working](ways-of-working.md): `learn` (Write code + explain), `fast` (Write code fast) or `explain` (Explain only). Older projects without it count as `learn` if any repo is `write`, otherwise `explain` |
| `mode` | `full` | `full` or `light` ([light mode](ways-of-working.md#light-mode)); `fast` always runs light |
| `rules_files` | `[".code-village/rules.md"]` | files of team rules every agent reads, for example `CONTRIBUTING.md` |

### Branches

| Key | Default | Meaning |
|---|---|---|
| `feature_branch` | `feature/<project>` | where approved work is merged, in every `write` repo |
| `base_branch` | the current branch | where the feature branch starts |
| `protected_branches` | `main`, `master`, `develop`, `release/*` | merging into these needs your OK (or is refused, see `git.restricted_mode`); `*` matches anything |

Task branches are always `agent/<task-slug>`.

### Repos

`repos` is a list. Each entry:

| Key | Required | Meaning |
|---|---|---|
| `name` | yes | a short name, used in maps and messages |
| `path` | yes | the folder, relative to the main repo (`"."` for itself) or absolute |
| `access` | yes | `write` (Village may change it) or `read` (only read it) |
| `language` | no | `go`, `python`, `typescript`… picks a [language checklist](https://github.com/everleepham/code-village-post/tree/main/templates/lang) when there is one |
| `test_cmd` | no | how to run its tests, for example `go test ./...`, `pytest -q`, `npm test` |
| `test_globs` | no | which files count as tests: the tester writes only these, the coder never writes them |

Suggested `test_globs`:

| Language | `test_globs` |
|---|---|
| Go | `["**/*_test.go", "**/testdata/**"]` |
| Python | `["tests/**", "**/test_*.py", "**/*_test.py", "**/conftest.py"]` |
| JavaScript / TypeScript | `["**/*.test.*", "**/*.spec.*", "**/__tests__/**"]` |
| Java / Kotlin | `["src/test/**"]` |

See [Several repos](several-repos.md).

### Limits

| Key | Default | Meaning |
|---|---|---|
| `limits.max_lines_per_step` | `100` | the most changed lines in one step; bigger steps are split |
| `limits.max_fix_attempts` | `3` (light: 2) | how many times the coder may fix a failing step before you are asked |
| `limits.max_patch_rounds` | `2` (light: 1) | automatic patch rounds after scoring |
| `limits.score_threshold` | `9` | every one of the seven scores must reach this |

### Git

| Key | Default | Meaning |
|---|---|---|
| `git.restricted_mode` | `ask` | what happens to risky git commands (push, rebase, amend, reset, deleting branches…): `ask` needs your OK each time, `deny` refuses them. See [Safety rules](safety.md) |
| `git.commit_convention` | `conventional` | commit subjects must look like `type(scope): summary`; `none` turns the check off |

### Scope

| Key | Default | Meaning |
|---|---|---|
| `scope.block_outside_repos` | `true` | refuse writes and git commands outside the listed repos and `.code-village/` (temporary folders are allowed) |

### Language

| Key | Default | Meaning |
|---|---|---|
| `language.explain` | `English` | the language of everything you read: answers, step cards, the tour, the handover, explanations of code. Any language works |
| `language.work` | `en` | the agents' working language among themselves; keep it `en` |

## Environment variables

| Variable | Meaning |
|---|---|
| `VILLAGE_PORT` | the dashboard hub's port (default `7788`) |
| `VILLAGE_HOME` | where the token, hub log and project registry are kept (default `~/.code-village`) |

## Rules and lessons

- `.code-village/rules.md`: rules your team always wants, in plain sentences. Start from the [example](https://github.com/everleepham/code-village-post/blob/main/templates/rules.example.md).
- `.code-village/lessons.md`: what the team learned along the way. Curate it with [`/village:lessons`](commands.md#villagelessons).
