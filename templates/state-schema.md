# Records

Village writes its records in `.code-village/` in the repo where it is set up. `/village:explain` and `/village:init` keep the folder out of git on this machine only (through `.git/info/exclude`).

| File | Written by | Content |
|---|---|---|
| `project.json` | `/village:init`, `/village:explain` the first time, you | the repos Village may read (all read-only) and the explanation language |
| `qa-log.md` | `/village:ask` | every question and its answer |
| `explain/<slug>/selection.json` | `/village:explain` (through `tools/explain.py`) | what is explained: the request, `kind` (author, pr, range, paths or flow) and `flow`, and one entry in `parts` per repo with its commits, base and head, and files with lines added and deleted |
| `explain/<slug>/map.json` | explainer (through `tools/map.py --map`) | the code map of the explained part and what it connects to; a flow has numbered `step`s on its edges and `lanes`, one per repo |
| `explain/<slug>/anatomy.json` | explainer (through `tools/anatomy.py`) | the functions, methods, interfaces, structs and classes inside, with file and lines; how they connect (calls, implements, uses, embeds, inherits); what outside the code they use, each with the line that uses it; and the simulation `runs`, each a list of steps |
| `explain/<slug>/domain.json`, `notes.json` | explainer (through `tools/explain.py`) | the technology panel (what it is, its features, which ones this code uses); a short note per part of the map |
| `explain/<slug>/explanation.md` | explainer | the written explanation, in the explanation language |
| `explain/locks/<session id>.json` | `/village:explain` | `{slug, since}`: while it is less than 2 hours old, the guard keeps **that** Claude Code session read-only; `any.json` (no session id known) holds every session for 30 minutes |

Outside the repo, `~/.code-village/` (or `VILLAGE_HOME`) holds the dashboard's token, the hub log and the list of projects the dashboard shows.
