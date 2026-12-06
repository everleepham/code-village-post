# Scoring rubric

Each criterion is scored with an integer from 1 to 10. The default pass threshold is **9 on every criterion**. A 9 means "a senior engineer would merge this without comments on this criterion"; a 10 means "exemplary, others should copy it".

| Score | General meaning |
|---|---|
| 10 | Exemplary. Nothing to improve within the scope. |
| 9 | Merge as is. At most a cosmetic nit. |
| 7–8 | Works, but a reviewer would leave real comments before merging. |
| 5–6 | Noticeable problems; needs another round. |
| 3–4 | Serious problems; large parts need rework. |
| 1–2 | Wrong or unsafe. |

## 1. Fit to brief
- **9–10**: every agreed rule (R) and edge case (E) is implemented and tested; nothing extra was added.
- **7–8**: one rule partly met or one edge case untested; or small unrequested additions.
- **≤ 6**: a rule is missing or behaves differently from what was agreed.

## 2. Security
- **9–10**: input validated at boundaries; authn/authz checked; no injection paths; no secrets or personal data in code, logs or errors; safe defaults; timeouts on outbound calls.
- **7–8**: one hardening gap with low impact (for example a missing length limit).
- **≤ 6**: any exploitable path, leaked secret, missing authorisation, or unsafe default.

## 3. Readability
- **9–10**: names say what things do; functions are short and single-purpose; matches the codebase style; comments only explain non-obvious "why".
- **7–8**: a few unclear names or one long function.
- **≤ 6**: hard to follow without the author; inconsistent style; misleading comments.

## 4. Reusability and extensibility
- **9–10**: no duplication; values that vary live in config; clear seams (interfaces, small functions) where change is likely; no premature abstraction.
- **7–8**: some duplication or a hard-coded value that should be configurable.
- **≤ 6**: copy-paste logic; tight coupling that blocks the obvious next change.

## 5. Clear, simple flow
- **9–10**: the happy path and error paths are easy to trace; the design is the simplest that meets the rules; no needless layers.
- **7–8**: one confusing branch or an extra layer that adds little.
- **≤ 6**: over-engineered or tangled control flow.

## 6. Practicality
- **9–10**: runs with real config; errors are actionable; logs and metrics help operators; performance fits expected load; easy to deploy and roll back.
- **7–8**: one operational gap (for example a vague error or missing log line).
- **≤ 6**: would cause trouble in production (silent failures, unbounded work, no way to diagnose).

## Severity scale for the report
| Severity | Meaning |
|---|---|
| Low | Cosmetic; safe to ship. |
| Medium | Should be fixed soon. |
| High | Fix before production. |
| Critical | Do not merge. |
