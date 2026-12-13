# Records

Village writes everything down in `.code-village/` in your main repo, so you can reread any decision, and so a task survives `/compact` or a restart. `/village:init` keeps the folder out of git on your machine only, through `.git/info/exclude`; your `.gitignore` is unchanged.

## Project

| File | Written by | Content |
|---|---|---|
| `project.json` | `/village:init`, `/village:mode`, you | the [configuration](configuration.md) |
| `state.json` | Postmaster | where the task stands; the dashboard reads it ([schema](https://github.com/everleepham/code-village-post/blob/main/templates/state-schema.md)) |
| `rules.md` | you | team rules every agent reads |
| `lessons.md` | Postmaster | lessons learned from your change requests, reverts, review findings and scores |
| `learning.jsonl` | planner | coding rules you picked up from reviews of your own ideas |
| `qa-log.md` | Postmaster | every question you asked and its answer |
| `decisions.md` | Postmaster | every letter you answered, with your words |
| `map.json` | context, planner, coder | the code map; it grows across tasks |
| `anatomy.json` | explainer | the [anatomy](dashboard.md#the-anatomy) of what the tasks changed: symbols with file and lines, and their links |

## One task

| File | Written by | Content |
|---|---|---|
| `brief.md` | Postmaster | the task as you gave it |
| `context.md` | context | the context report: structure, conventions, tests, touch points, risks |
| `tour.md` | explainer | the codebase tour, in your language |
| `interrogation.md` | Postmaster | every question round and your answers, word for word |
| `understanding.md` | planner | the understanding you approved (rules R1, R2…, edge cases E1, E2…) |
| `idea-review-<n>.md` | planner | the review of an idea you proposed at the plan letter |
| `plan.md` | planner | the approaches, the steps and the test plan |
| `baseline.md` | tester | which tests were green before the first step |
| `steps/step-NN.md` | Postmaster | one card per step |
| `steps/patch-NN.md` | Postmaster | one card per patch |
| `reports/step-NN/*.md` | coder, tester, reviewer | the full report of every attempt |
| `evaluation-<round>.md` | evaluator | the report card of each scoring round |
| `report.md` | evaluator | the problem report, when scores stay low |
| `HANDOVER.md` | explainer | the handover booklet, in your language |

## Explanations

Each `/village:explain` gets a folder `explain/<slug>/`:

| File | Content |
|---|---|
| `selection.json` | what is explained: your words, the kind (person, pull request, range, paths or flow), and per repo the commits, the base and head, and the files with lines added and deleted |
| `map.json` | the map of the explained part and what it connects to; a flow also has numbered steps and one lane per repo |
| `domain.json` | the technology panel: what it is, its features, and which ones this code uses |
| `notes.json` | a short note per part of the map |
| `anatomy.json` | the functions, interfaces and structs inside the explained part, how they connect, what outside the code they use (each with its line), and the simulation's steps |
| `explanation.md` | the written explanation, in your language |

`explain/locks/<session id>.json` keeps one Claude Code session read-only while it explains. See [Explain only](explain.md#nothing-changes-only-in-this-session).

## Outside the repo

`~/.code-village/` (or `VILLAGE_HOME`) holds the dashboard's token, the hub log (`hub.log`) and the list of projects the dashboard shows.
