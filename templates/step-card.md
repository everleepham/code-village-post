# Step NN — <title>

| | |
|---|---|
| Status | waiting for approval / approved / reverted / failing |
| Repos | <repo (+a −b non-test lines)> |
| Commits | <repo>@<short sha> |
| Tests | <T ids>: <passed>/<total>; regression: <repo: passed/total> |
| Review | <APPROVE / CHANGES_REQUIRED>, <n> findings (<blockers>/<majors>/<minors>) |
| Rules covered | R.., E.. |

## In short
<1–2 plain sentences: what this step means for you, for example "A refund now happens only once, even if the app sends it twice.">

## Where this fits
<1–2 plain sentences about the existing code this step plugs into: who calls it, what it calls, using the code map labels, for example "Refund service, called by the Refund API, now asks Idempotency keys before it reaches the Payment gateway.">

## What changed
- `<repo>/<path>`: <one line, in plain words>

## Why this way
<2–5 short sentences from the coder: the decision and the rejected alternative, in plain language>

## New words
- <term>: <plain meaning, at most about 15 words>   (omit this section if there are none)

## Tests
| ID | Test | Result |
|---|---|---|

## Review findings
| # | Severity | Where | Finding | Status |
|---|---|---|---|---|

## Open concerns
<or "none">

## Human decision
<filled in at the gate: approved / changes requested (with the human's words) / reverted>
