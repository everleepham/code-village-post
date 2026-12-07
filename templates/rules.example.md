# Project rules

Every Code Village agent reads this file before it starts. Write the conventions your team actually enforces in review, one line each. Delete the sections you do not need. These rules win over the agents' defaults (but never over the safety rails).

## Code style and structure
- <e.g. Handlers stay thin: parse, call a service, map errors. Business logic lives in `internal/service`.>
- <e.g. New config goes through `config.Load()`; no `os.Getenv` outside `config/`.>

## Errors and logging
- <e.g. Use `apperr.New(code, msg)` for errors returned to clients; never expose internal messages.>
- <e.g. Log with the request logger from the context; include `request_id`.>

## Security
- <e.g. Every new endpoint needs an authz check through `auth.Require(scope)`.>

## Testing
- <e.g. New behaviour needs a unit test and, for endpoints, one HTTP test with `httptest`.>

## Commits and branches
- <e.g. Commit subjects in English, imperative mood, under 72 characters.>

## Never
- <e.g. Never change generated files under `gen/`; change the `.proto` and regenerate.>
