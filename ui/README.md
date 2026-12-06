# Dashboard

- `dashboard/index.html`: the live page served by the hub (`server/hub.py`). It reads `/api/projects` and `/api/projects/<id>` every few seconds and stamps gates through `/api/gates/<id>/decision`. All API calls carry the `X-Village-Token` header; the token arrives once in the link (`?t=…`), is kept in `sessionStorage` for the tab, and is removed from the address bar.
- `mockup/index.html`: the original static design with sample data, kept for design work.

## Hub API (all JSON, all need the token)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | liveness |
| GET | `/api/projects` | registered projects with phase, step and whether a gate is open |
| GET | `/api/projects/<id>` | state, repos, open gate (with chat), Q&A log, step cards, report |
| GET | `/api/projects/<id>/records/<name>` | `plan.md`, `understanding.md`, `steps/step-NN.md`, `HANDOVER.md`, … |
| POST | `/api/projects/register` | `{root}` |
| POST | `/api/gates` | open a gate `{project_root, kind, step, title, summary, choices}` |
| GET | `/api/gates/<id>/wait?timeout=s` | long-poll for `decided` / `question` / `pending` |
| POST | `/api/gates/<id>/decision` | `{decision, text}` from the page |
| POST | `/api/gates/<id>/question` | `{text}` from the page |
| POST | `/api/gates/<id>/answer` | `{question, answer}` from the Postmaster |
| POST | `/api/gates/<id>/close` | the human answered in the chat instead |
