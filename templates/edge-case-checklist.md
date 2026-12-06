# Edge-case checklist

The Planner walks these groups **in order** during interrogation. For each group it asks only the questions that matter for the task, tied to real code paths, each with a suggested default. A group may be skipped with a one-line reason.

## 1. Inputs
- Empty, null, missing field, zero, negative, huge values, very long strings
- Wrong type or format, invalid encoding, unicode and emoji, leading/trailing spaces, case differences
- Duplicates in a list, unexpected extra fields, unknown enum values
- Boundary values (limits, off-by-one, page size, max length)

## 2. Dependencies failing
- Database, cache, queue or external API is down, slow, or times out
- A dependency returns an error, an empty result, partial data, or an unexpected shape
- Retries: how many, with what backoff, and what the caller sees meanwhile

## 3. State and repeat calls
- The same request arrives twice (idempotency); a retry after a timeout
- Failure halfway through a multi-step change (partial writes, compensation, rollback)
- Out-of-order events; stale data; the record was deleted or changed in between

## 4. Concurrency
- Two requests for the same resource at the same time (race conditions, double spend)
- Locks, transactions and isolation level; long-running jobs overlapping
- Background workers and cron running while a deploy happens

## 5. Security and permissions
- Who may call this? What if they are not authenticated, or not authorised for this resource?
- Injection (SQL, command, template, path traversal), SSRF, mass assignment
- Sensitive data in logs, errors, URLs or responses; secrets in config
- Rate limiting and abuse

## 6. Compatibility
- Existing callers, clients and stored data: what must keep working unchanged?
- API/contract versioning across repos; database migration and backfill; rollback of the migration
- Feature flags; old and new versions running side by side during deploy

## 7. Scale and performance
- Expected and peak volume; the largest realistic payload
- N+1 queries, unbounded loops or lists, memory growth, pagination
- Timeouts and latency budgets

## 8. Environment and configuration
- Missing or wrong config, defaults, per-environment differences (dev/staging/prod)
- Time zones, daylight saving, clocks, locale and number formats
- File system, permissions, container limits

## 9. Observability and operations
- What is logged (and what must never be), metrics, alerts, trace ids
- Error messages for users vs for operators
- How support finds out this failed and how to recover by hand
