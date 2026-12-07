# Python pack

Read by the coder, tester and reviewer when a repo's `language` is `python`. The reviewer and evaluator also run the plugin's quality tool (`tools/quality.py --lang python`, command in their instructions):
(`ruff` and `bandit` on changed files when installed, `mypy` when the repo configures it, plus the secret scan).

## Coder
- Type hints on public functions; follow the repo's style (the formatter and linter in `pyproject.toml`).
- Raise specific exceptions; never bare `except:`; do not swallow errors; keep the original with `raise ... from err`.
- No mutable default arguments (`def f(x=[])`); use `None` and create inside.
- Resources with context managers (`with open(...)`, sessions, locks).
- Outbound calls with timeouts (`requests.get(url, timeout=...)`); retries with backoff where the plan says so.
- SQL with parameters, never f-strings; no `eval`/`exec`/`pickle` on untrusted data; `yaml.safe_load`, `subprocess` without `shell=True` for user input.
- Money as integer cents or `Decimal`, never float.
- Time: timezone-aware `datetime` (`datetime.now(timezone.utc)`); inject the clock for testability.
- Log with `logging`, not `print`; never log secrets or personal data.

## Tester
- Use the repo's framework (pytest or unittest). Prefer pytest fixtures and `@pytest.mark.parametrize` when pytest is used.
- `tmp_path` / `tempfile` for files, `monkeypatch` or `unittest.mock` for time, env and network; no real network.
- One behaviour per test; names say the scenario: `test_retry_with_same_key_returns_first_refund`.
- Assert on the error type and message for failure cases (`pytest.raises(RefundError, match=...)`).
- Run the full `test_cmd`; if coverage is configured, do not lower it.

## Reviewer (extra checks)
- Mutable defaults, late-binding closures in loops, shared class attributes used as instance state.
- Broad `except Exception` that hides bugs; missing `finally`/context managers.
- Thread/async safety: blocking calls inside `async def`, shared dicts across threads without locks.
- Float money, naive datetimes, missing timeouts.
- Security: `bandit` findings, injection (SQL, shell, template), unsafe deserialization, path traversal, secrets in code.
