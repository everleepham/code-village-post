# Contributing

## Commit messages

Every commit subject follows Conventional Commits with a scope:

```
<type>(<scope>): <summary>
```

- **type**: `feat` (new behaviour), `fix` (bug fix), `docs`, `chore`, `refactor`, `test`, `perf`, `build`, `ci`, `style` or `revert`. Add `!` before the colon for a breaking change.
- **scope**: the area touched, in lower case: `guard`, `hub`, `dashboard`, `explain`, `anatomy`, `agents`, `skills`, `templates`, `docs`, `site`, `ci`, …
- **summary**: imperative, lower case, no trailing period, under 72 characters.

Examples: `feat(anatomy): add simulate`, `fix(guard): allow git blame`, `docs(readme): describe the map`.

CI checks the subjects of every pushed commit (`.github/scripts/check_commits.py`).

## Tests

```bash
python3 -m unittest discover -s tests -v
claude plugin validate .
```
