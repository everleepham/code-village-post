# Dashboard

One page, served by the hub (`server/hub.py`): a list of projects, each with its explanations. Click an explanation to open its map; from there, **Anatomy** and **▶ Simulate**.

| File | What it is |
|---|---|
| `dashboard/index.html` | The page: header, night toggle, the project list. |
| `dashboard/app.js` + `app.css` | Hub API calls, the token, the Markdown renderer, night mode, the project list (refreshed every 5 s while no explanation is open). Exposes `window.Village`. |
| `dashboard/map.js` + `map.css` | The explain view: code and diff on one side, the map (lanes and numbered steps for a flow) on the other, and the technology panel. Exposes `window.VillageMap = {open(slug), close()}`. |
| `dashboard/anatomy.js` | The anatomy (functions, interfaces, structs, services outside the code, and their calls) and the simulation player. Exposes `window.VillageAnatomy`. |

The token arrives once in the link (`?t=…`), is kept in `sessionStorage` for the tab, and is removed from the address bar. All API calls carry it as `X-Village-Token`. The hub serves only the files listed in its `STATIC` table, answers only to `127.0.0.1` and `localhost`, and never writes to a repo.

## Hub API (all JSON, all need the token)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | liveness: `{ok, version, busy}`; `busy` is always false since 0.13 |
| POST | `/api/shutdown` | stop this hub so a newer version can start |
| GET | `/api/projects` | registered projects: name, repos, number of explanations, the latest one; newest first |
| GET | `/api/projects/<id>` | `{summary, repos, explain_language}` |
| GET | `/api/projects/<id>/map` | the code map left by Village 0.12 and earlier (`.code-village/map.json`), or an empty one |
| GET | `/api/projects/<id>/code?repo=&path=&mode=file\|diff&explain=<slug>` | one file of a listed repo, read only. `diff` needs `explain`: it is the diff of the explained commits only. Refuses paths outside the repo, `.git`, secret files (403), large (413) and binary (415) files |
| GET | `/api/projects/<id>/explains` | explanations, newest first: slug, request, who, commits, files, active |
| GET | `/api/projects/<id>/explains/<slug>` | one explanation: selection, map, anatomy, domain (technology and features), notes, `explanation.md`, and for the big picture `overview` (each repo's size and languages, the flows to explain next) |
| POST | `/api/projects/register` | `{root}` |
