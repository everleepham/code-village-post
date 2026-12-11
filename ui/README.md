# Dashboard

Two views of the same post office, served by the hub (`server/hub.py`):

| File | What it is |
|---|---|
| `dashboard/index.html` + `globe.js` | **Snow-globe view** (default): a shelf of snow globes, one per project, each holding an origami post office built with Three.js. Falls back to the paper view without WebGL, with reduced motion, or when you chose the paper view. |
| `dashboard/paper.html` + `paper.js` | **Paper view**: the cut-paper diorama. |
| `dashboard/map.js` + `map.css` | The **code map** split screen, shared by both views: code and diff on one side, the component network from `map.json` on the other. |
| `dashboard/app.js` + `app.css` | Everything both views share: hub API calls, the letter and its stamps (including the QUESTIONS form), the help desk, records, the route, scores, notifications and polling. A view only draws the scene, through the hooks documented at the top of `app.js`. |
| `dashboard/vendor/three.min.js` | Three.js r128 (MIT, see `three.LICENSE`), bundled so the page works offline. |

The token arrives once in the link (`?t=…`), is kept in `sessionStorage` for the tab, and is removed from the address bar. All API calls carry it as `X-Village-Token`. The hub serves only the files listed in its `STATIC` table.

## Hub API (all JSON, all need the token)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | liveness: `{ok, version, busy}`, `busy` while a gate is open |
| POST | `/api/shutdown` | stop this hub so a newer version can start; refused (409) while a gate is open |
| GET | `/api/projects` | registered projects with phase, step and whether a gate is open |
| GET | `/api/projects/<id>` | state, repos, open gate (with chat), Q&A log, step cards, report |
| GET | `/api/projects/<id>/map` | the code map (`.code-village/map.json`), or an empty one |
| GET | `/api/projects/<id>/code?repo=&path=&mode=file\|diff` | one file of a listed repo, read only; `diff` is against the feature branch, untracked files show as all new; with `&explain=<slug>` it is the diff of the explained commits only. Refuses paths outside the repo, `.git`, secret files (403), large (413) and binary (415) files |
| GET | `/api/projects/<id>/explains` | `/village:explain` sessions, newest first: slug, request, who, commits, files, active |
| GET | `/api/projects/<id>/explains/<slug>` | one explanation: selection, map, domain (technology and features), notes, `explanation.md` |
| GET | `/api/projects/<id>/records/<name>` | `plan.md`, `understanding.md`, `steps/step-NN.md`, `HANDOVER.md`, `lessons.md`, `rules.md`, … |
| POST | `/api/projects/register` | `{root}` |
| POST | `/api/gates` | open a gate `{project_root, kind, step, title, summary, choices, questions}` |
| GET | `/api/gates/<id>/wait?timeout=s` | long-poll for `decided` / `question` / `pending` |
| POST | `/api/gates/<id>/decision` | `{decision, text, answers}` from the page |
| POST | `/api/gates/<id>/question` | `{text}` from the page |
| POST | `/api/gates/<id>/answer` | `{question, answer}` from the Postmaster |
| POST | `/api/gates/<id>/close` | the human answered in the chat instead |
