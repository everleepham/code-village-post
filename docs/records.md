# Records

Village writes everything down in `.code-village/` in your main repo, so you can reopen any explanation later. The folder is kept out of git on your machine only, through `.git/info/exclude`; your `.gitignore` is unchanged.

## Project

| File | Written by | Content |
|---|---|---|
| `project.json` | `/village:explain`, `/village:init`, you | the [configuration](configuration.md) |
| `qa-log.md` | `/village:ask` | every question you asked and its answer |

## Explanations

Each `/village:explain` gets a folder `explain/<slug>/`:

| File | Content |
|---|---|
| `selection.json` | what is explained: your words, the kind (person, pull request, range, paths or flow), and per repo the commits, the base and head, and the files with lines added and deleted |
| `map.json` | the map of the explained part and what it connects to; a flow also has numbered steps and one lane per repo |
| `domain.json` | the technology panel: what it is, its features, and which ones this code uses |
| `notes.json` | a short note per part of the map |
| `overview.json` | the big picture only: each repo's parts, imports, entry points and technologies from the scan, and the flows to explain next |
| `anatomy.json` | the functions, interfaces and structs inside the explained part, how they connect, what outside the code they use (each with its line), and the simulation's steps |
| `explanation.md` | the written explanation, in your language |

`explain/locks/<session id>.json` keeps one Claude Code session read-only while it explains. See [Explaining code](explain.md#nothing-changes-only-in-this-session).

## From earlier versions

A project used with Village 0.12 or earlier may still hold the records of its code-writing tasks (`state.json`, `plan.md`, `steps/`, `HANDOVER.md`, `lessons.md`, a project-wide `map.json`, …). Village 0.13 leaves them alone. The dashboard still opens the old code map from the menu of the explain view, if it has parts; delete the files if you no longer want them.

## Outside the repo

`~/.code-village/` (or `VILLAGE_HOME`) holds the dashboard's token, the hub log (`hub.log`) and the list of projects the dashboard shows.
