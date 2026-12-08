# Changelog

Village follows [Semantic Versioning](https://semver.org/). Before 1.0, a minor version can change how a run works.

## 0.7.0 — 2026-12-08

### Added
- **Light mode** for plans with usage limits: `"mode": "light"` in `project.json`, or `/village:start <task> --light`. Every question and gate stays; tests, reviews, patch rounds and the handover cost less.
- **Codebase tour**: before the understanding gate, the explainer explains in plain words how the parts the task touches work today. It opens from Records on the dashboard.
- **Plain-language guide** (`templates/plain-language.md`) for everything the human reads: the point first, short sentences, a **New words** box, everyday comparisons. Step cards start with **In short** and **Where this fits**.
- **Explanation language**: each project chooses the language of answers, the tour and the handover (`language.explain`, English by default). The help desk label follows it.
- A start-up warning when Python 3.10+ is missing, and a Python check in `/village:init` and `/village:status`.

### Changed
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
