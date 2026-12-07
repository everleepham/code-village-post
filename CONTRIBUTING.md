# Contributing

## Commit messages

Every commit subject follows Conventional Commits with a scope:

```
<type>(<scope>): <summary>
```

- **type**: `feat` (new behaviour), `fix` (bug fix), `docs`, `chore`, `refactor`, `test`, `perf`, `build`, `ci`, `style` or `revert`. Add `!` before the colon for a breaking change.
- **scope**: the area touched, in lower case: `guard`, `hub`, `mcp`, `dashboard`, `agents`, `skills`, `templates`, `site`, `ci`, …
- **summary**: imperative, lower case, no trailing period, under 72 characters.

Examples: `feat(dashboard): add snow-globe view`, `fix(guard): allow git merge --abort`, `docs(readme): explain the gates`.

CI checks the subjects of every pushed commit (`.github/scripts/check_commits.py`). The plugin's own guard applies the same rule to the commits its agents make in your projects (turn it off with `"git": {"commit_convention": "none"}` in `.code-village/project.json`).

## Tests

```bash
python3 -m unittest discover -s tests -v
claude plugin validate .
```
