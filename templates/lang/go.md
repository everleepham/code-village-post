# Go pack

Read by the coder, tester and reviewer when a repo's `language` is `go`. The reviewer and evaluator also run the plugin's quality tool (`tools/quality.py --lang go`, command in their instructions):
(gofmt on changed files, `go vet`, and `staticcheck` / `gosec` when installed, plus the secret scan).

## Coder
- Return errors, do not panic; wrap with context: `fmt.Errorf("refund %s: %w", id, err)`. Compare with `errors.Is` / `errors.As`.
- Pass `context.Context` as the first parameter through every call that does I/O; respect cancellation; never store it in a struct.
- Every goroutine has an owner and a way to stop (context, done channel, `errgroup`). No fire-and-forget.
- Close what you open: `defer rows.Close()`, `defer resp.Body.Close()`, check the error of `Close` on writers.
- Outbound HTTP: a client with a timeout; never `http.DefaultClient` for external calls.
- SQL: placeholders only, never string formatting; check `rows.Err()`.
- Keep interfaces small and defined where they are used; accept interfaces, return structs.
- Exported names get a doc comment. Follow `gofmt` and the repo's package layout.
- No global mutable state; protect shared maps with a mutex or use `sync.Map` deliberately.

## Tester
- Table-driven tests with named cases: `tests := []struct{ name string; ... }` and `t.Run(tc.name, ...)`.
- `t.Helper()` in helpers, `t.Cleanup` / `t.TempDir()` for resources, `t.Parallel()` only when the code is safe for it.
- Use `httptest.Server` / `httptest.NewRecorder` instead of real network; inject clocks instead of `time.Sleep`.
- Run `go test ./...`; also `go test -race ./...` for code that touches goroutines or shared state.
- Put fixtures in `testdata/`.

## Reviewer (extra checks)
- Ignored errors (`_ = f()`, unchecked `Close`/`Write`), shadowed `err`, nil map writes, loop variable capture in goroutines on Go < 1.22.
- Goroutine or ticker leaks, missing `ctx.Done()` handling, unbounded channels.
- Data races on maps and slices; missing locks around shared state.
- `defer` inside loops; `time.After` in hot loops.
- Integer overflow on money (use int64 cents), float for currency.
- Security: `gosec` findings, `exec.Command` with user input, path traversal via `filepath.Join` with user input, TLS `InsecureSkipVerify`.
