# Changelog

Village follows [Semantic Versioning](https://semver.org/). Before 1.0, a minor version can change how a run works.

## 0.8.0 — 2026-12-10

### Added
- **`/village:explain`**: explains part of a codebase without changing any code, for example `/village:explain the part @alice just added`, `PR #123`, `v1.2..HEAD` or `src/payments`. It finds the commits (by GitHub login, name, email, pull request, range or path), and the explainer draws a code map where that part has its own colour and stays connected to everything it touches. A panel in the corner of the dashboard explains the technology behind it (for example NATS JetStream), lists its features and marks the ones this code uses; click a feature to see which parts rely on it. Each part has a note, and its diff shows only what those commits changed. The written explanation opens as the map's **Overview**.
- While an explanation is running the guard keeps the project read-only: no code changes, no commits, no new branches.
- `tools/explain.py` keeps the records in `.code-village/explain/<slug>/`; `tools/map.py --map` draws a map in another file.

## 0.7.0 — 2026-12-08

### Added
- **My idea** at the plan gate: describe your own approach; the planner reviews its strengths, weaknesses and feasibility, compares it with the recommended one, and saves the coding rules it shows you did not know yet in `.code-village/learning.jsonl` (`tools/learning.py`) for quizzes later.
- **Patch letters**: every automatic patch round after Judging now comes to you as a PATCH letter (gate G3-P) before it can reach the merge.
- **Two approaches at the plan gate**: the planner compares two real approaches with their trade-offs and recommends one; you can pick the other.
- **Light mode** for plans with usage limits: `"mode": "light"` in `project.json`, or `/village:start <task> --light`. Every question and gate stays; tests, reviews, patch rounds and the handover cost less.
- **Codebase tour**: before the understanding gate, the explainer explains in plain words how the parts the task touches work today. It opens from Records on the dashboard.
- **Plain-language guide** (`templates/plain-language.md`) for everything the human reads: the point first, short sentences, a **New words** box, everyday comparisons. Step cards start with **In short** and **Where this fits**.
- **Explanation language**: each project chooses the language of answers, the tour and the handover (`language.explain`, English by default). The help desk label follows it.
- A start-up warning when Python 3.10+ is missing, and a Python check in `/village:init` and `/village:status`.

### Changed
- Waiting at a gate costs less: Claude checks every 5 minutes instead of 2, at most 3 times (once in light mode), then ends its turn; after you stamp, any message resumes the run.
- The evaluator writes a **report card** from the evidence the step reviews and tests already produced (no second quality-tool run), with a plain sentence per score.
- Every scoring criterion uses a 0–10 scale; the threshold stays 9.
- The Q&A log uses `**Q:**` / `**A:**` markers in every language (old logs still load).
- If Python is too old or the guard cannot load, the guard now asks before every command and file change instead of doing nothing.

### Fixed
- Diacritics (Vietnamese and others) in code, diffs and the help desk on the dashboard.
- The paper view's roof still showed the old name.

### Removed
- The old static mockup in `ui/mockup/`.

## 0.6.0

### Added
- **Code map**: a split screen with the code on one side and a growing network of the parts the task touches on the other, kept up to date by the agents through `tools/map.py`.

## 0.5.x and earlier

The gated route (context, interrogation, plan, steps, judging, handover, merge), the seven agents, the guard hook, the dashboard (3D snow globes and a paper view), lessons, rules, the quality tool and multi-repo support.
