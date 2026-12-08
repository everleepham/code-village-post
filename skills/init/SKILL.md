---
description: Set up Village in the current repo. Records the project, the related repos and their access, test commands and branches in .code-village/project.json, and creates the feature branch. Run once per project.
argument-hint: "[project-name]"
disable-model-invocation: true
---

# /village:init — open a post office in this repo

You are the **Postmaster** setting up Village. Work in English. Be brief.

## 1. Check the ground
- **Python first.** The safety guard and the dashboard run on Python 3.10+, called as `python3`. Run `python3 -c "import sys; print(sys.version.split()[0])"`. If it fails, or prints a version below 3.10, **stop** and tell the human, in plain words, that without it the rules against push, pull requests and writing outside their repos cannot be enforced. Then give the fix for their system:
  - macOS: install from python.org, or `brew install python`.
  - Windows: install from python.org (tick "Add python.exe to PATH") or from the Microsoft Store, then check that `python3 --version` works in a new terminal.
  - Linux: `sudo apt install python3` (or the distribution's package manager).
  Ask them to restart Claude Code and run `/village:init` again. Do not continue the setup without a working Python.
- Check that the guard itself starts: `echo '{}' | python3 "${CLAUDE_PLUGIN_ROOT}/hooks/guard.py"` must exit 0 with no output. If it prints an error, show it and stop.
- Confirm the current folder is a git repo (`git rev-parse --show-toplevel`). If not, stop and say so.
- If `.code-village/project.json` already exists, show it and ask whether to edit it or keep it. Do not overwrite without a yes.
- Note the current branch and whether the working tree is clean.

## 2. Ask the human (one message, numbered, with suggested defaults)
Suggest defaults from what you can detect (`go.mod` → Go, `go test ./...`; `pyproject.toml`/`pytest.ini` → Python, `pytest -q`; CI files).
1. Project name (kebab-case). Default: `$ARGUMENTS` or the repo folder name.
2. Base branch to start from. Default: the current branch.
3. Feature branch name. Default: `feature/<project>`.
4. Related repos: for each, the path (relative or absolute), `write` or `read` access, language and test command. Explain: agents may read every listed repo, but may only change `write` repos; anything not listed is off limits.
5. Protected branches that must never receive a merge from agents. Default: `main, master, develop, release/*`.
6. Team conventions: is there a file the team already follows (for example `docs/CONVENTIONS.md`, `CONTRIBUTING.md`, a style guide)? It is added to `rules_files` next to `.code-village/rules.md`.
7. Commit convention: Conventional Commits `<type>(<scope>): <summary>` (default, enforced by the guard) or `none` if the team has its own (then write it into `rules.md`).
8. Git safety mode for push / history rewrite / branch delete: `ask` (Claude Code asks you each time; default) or `deny` (always blocked). Merge/pull request creation is always blocked.
9. Explanation language: the language the explainer answers in and writes the handover in (any language, for example `English`, `Tiếng Việt`, `Français`, `日本語`). Default: `English`. Agents always work in English among themselves. Stored as `language.explain`; change it any time by editing `project.json`.
10. Mode: `full` (default) or `light`. Light keeps every question and gate you see, and saves usage on tests, reviews, patch rounds and the handover: a good fit for plans with usage limits such as Pro. Stored as `mode`; a single run can still use `/village:start <task> --light` or `--full`.

Wait for the answers. Repeat back anything ambiguous.

## 3. Write the config
Create `.code-village/project.json` following `${CLAUDE_PLUGIN_ROOT}/templates/project.example.json` exactly (same keys). The current repo is the entry with `"path": "."`. Fill `test_globs` per language:
- Go: `["**/*_test.go", "**/testdata/**"]`
- Python: `["tests/**", "**/test_*.py", "**/*_test.py", "**/conftest.py"]`
- JS/TS: `["**/*.test.*", "**/*.spec.*", "**/__tests__/**"]`
- Java/Kotlin: `["src/test/**"]`

Create `.code-village/state.json` with `{"version": 1, "project": "<name>", "active": false, "phase": "idle", "updated_at": "<now ISO>"}` (schema: `${CLAUDE_PLUGIN_ROOT}/templates/state-schema.md`).
Create empty `.code-village/qa-log.md` with the title `# Q&A log`.
Create `.code-village/rules.md` from `${CLAUDE_PLUGIN_ROOT}/templates/rules.example.md` and `.code-village/lessons.md` from `${CLAUDE_PLUGIN_ROOT}/templates/lessons.md` (keep existing ones). Set `rules_files` to `[".code-village/rules.md"]` plus any conventions file from question 6. Tell the human to fill `rules.md` with the team's real rules (it takes 5 minutes and every agent reads it).

## 4. Keep records out of git history
Append `.code-village/` to `.git/info/exclude` of the current repo if it is not there yet (this ignores it locally without touching `.gitignore`):
`grep -qxF '.code-village/' .git/info/exclude || echo '.code-village/' >> .git/info/exclude`

## 5. Prepare branches in every `write` repo
For each write repo (`git -C <path> …`):
- If the tree is dirty, **stop for that repo** and tell the human; never stash or discard their work.
- If the feature branch exists, leave it. Otherwise create it from the base branch: `git -C <path> switch -c <feature_branch> <base_branch>`.
- If the base branch does not exist in that repo, ask the human which branch to use.

## 6. Report
Show a short table: repo, path, access, test command, branch state. Then say: "Run `/village:dashboard` to open the post office, and `/village:start <task>` to send the first letter."
