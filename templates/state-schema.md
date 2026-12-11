# `.code-village/state.json`

The single source of truth for where a run stands. The Postmaster (the `/village:start` skill) rewrites it after every phase change, agent hand-off and gate. The guard hooks read `active`, and the dashboard (M2) reads everything.

```json
{
  "version": 1,
  "project": "payment-refund",
  "task": "idempotent-refunds",
  "task_branch": "agent/idempotent-refunds",
  "feature_branch": "feature/payment-refund",
  "active": true,
  "phase": "step",
  "step": { "current": 3, "total": 6 },
  "gate": {
    "id": "3f2a9c1b7e44",
    "open": true,
    "kind": "step",
    "step": 3,
    "since": "2026-12-06T16:41:00Z",
    "card": ".code-village/steps/step-03.md"
  },
  "agents": {
    "context":   { "status": "done",    "note": "3 repos scanned" },
    "planner":   { "status": "done",    "note": "14 questions, plan approved" },
    "coder":     { "status": "idle",    "note": "3 commits" },
    "tester":    { "status": "done",    "note": "12/12 passed" },
    "reviewer":  { "status": "done",    "note": "step 3 approve, 1 minor" },
    "evaluator": { "status": "waiting", "note": "runs after step 6" },
    "explainer": { "status": "idle",    "note": "qa-log: 9 entries" }
  },
  "steps": [
    {
      "n": 1,
      "title": "Add Idempotency-Key parsing",
      "status": "approved",
      "commits": { "payment-service": "1a2b3c4" },
      "lines": 48,
      "tests": "4/4",
      "review": "APPROVE"
    }
  ],
  "patch_round": 0,
  "progress": "Steps 1-2 approved (key parsing, Redis store). Next: step 3, reject duplicates. Open: TTL config name.",
  "scores": null,
  "log": [
    { "t": "2026-12-06T16:41:00Z", "agent": "reviewer", "msg": "step 3 OK, 1 minor note" }
  ],
  "updated_at": "2026-12-06T16:41:00Z"
}
```

## Fields
| Field | Values |
|---|---|
| `mode` | `"full"` or `"light"`: the usage mode of this run (see /village:start) |
| `active` | `true` while a run is in progress. While true, the guard blocks the main session from writing outside `.code-village/`. |
| `phase` | `idle`, `context`, `interrogation`, `plan`, `step`, `judging`, `handover`, `final`, `done` |
| `gate.id` | the dashboard gate id from `gate_open`, when the dashboard is used |
| `gate.kind` | `understanding` (G1), `plan` (G2), `step` (G3), `patch` (G3-P, a patch round after Judging), `split`, `final` (G4) |
| `agents.*.status` | `idle`, `working`, `done`, `waiting`, `blocked` |
| `steps[].status` | `in_progress`, `waiting`, `approved`, `reverted`, `failing`, `skipped` |
| `scores` | `null`, or `{ "round": n, "fit": n, "security": n, "readability": n, "reuse": n, "flow": n, "practicality": n, "impact": n (no collateral damage), "all_pass": bool }`, every score 0–10 |
| `progress` | 3–5 lines written after each approved step, so a resume or `/compact` loses nothing |
| `log` | the last 50 entries, newest last |

## Other records in `.code-village/`
| File | Written by | Content |
|---|---|---|
| `project.json` | `/village:init` | repos, access, test commands, branches, limits |
| `brief.md` | Postmaster | the task as given |
| `context.md` | context | the context report |
| `interrogation.md` | Postmaster | every question round and the human's answers, verbatim |
| `tour.md` | explainer | the codebase tour: how the parts this task touches work today, in plain words (explanation language) |
| `idea-review-<n>.md` | planner | the review of an idea the human proposed at the plan gate: strengths, weaknesses, feasibility, rules worth remembering |
| `learning.jsonl` | planner (through `tools/learning.py`) | coding rules the human did not know yet, one JSON object per line, kept for quizzes later |
| `understanding.md` | planner | the confirmed understanding summary (R/E rules) |
| `plan.md` | planner | steps and test plan |
| `steps/step-NN.md` | Postmaster | one card per step |
| `evaluation-<round>.md` | evaluator | score tables |
| `report.md` | evaluator | problem report when the score stays below the threshold |
| `map.json` | context, planner, coder (through `tools/map.py`) | the code map: components, links, which task added or changed them; grows across tasks |
| `baseline.md` | tester | test results of every repo before the first step |
| `HANDOVER.md` | explainer | the handover booklet (in the explanation language) |
| `reports/step-NN/*.md` | coder, tester, reviewer | full reports of each attempt; agents return only a summary to the Postmaster |
| `rules.md` | the human | team rules every agent reads (more files can be listed in `rules_files`) |
| `lessons.md` | Postmaster | lessons learned from change requests, reverts, review findings and scores; every agent reads it |
| `qa-log.md` | Postmaster | every question the human asked and the answer |
| `decisions.md` | Postmaster | every gate decision with the human's words |
| `explain/<slug>/selection.json` | `/village:explain` (through `tools/explain.py`) | what is explained: the request, `kind` (author, pr, range, paths or flow) and `flow`, and one entry in `parts` per repo with its commits, base and head, and files with lines added and deleted |
| `explain/<slug>/map.json` | explainer (through `tools/map.py --map`) | the map of the explained part and what it connects to; a flow has numbered `step`s on its edges and `lanes`, one per repo |
| `explain/<slug>/domain.json`, `notes.json` | explainer (through `tools/explain.py`) | the technology behind it with its features (and which ones this code uses); a short note per part |
| `explain/<slug>/explanation.md` | explainer | the written explanation, in the explanation language |
| `explain/locks/<session id>.json` | `/village:explain` | `{slug, since}`: while it is less than 2 hours old, the guard keeps **that** Claude Code session read-only; `any.json` (no session id known) holds every session for 30 minutes |
