# Configuration

Everything is in `.code-village/project.json` in your main repo. `/village:explain` or `/village:init` writes it; you can edit it by hand at any time. Changes apply from the next command.

## A full example

```json
{
  "project": "shop",
  "repos": [
    {"name": "shop-api", "path": ".", "access": "read"},
    {"name": "inventory-worker", "path": "../inventory-worker", "access": "read"},
    {"name": "warehouse-sync", "path": "../warehouse-sync", "access": "read"}
  ],
  "rules_files": ["CONTRIBUTING.md"],
  "language": {"explain": "English"}
}
```

## The keys

| Key | Default | Meaning |
|---|---|---|
| `project` | the folder name | the project's name, shown on the dashboard |
| `repos` | this repo | every repo an explanation may look in; see below |
| `rules_files` | none | team convention files the explainer skims first, because they often say why the code looks the way it does (`CONTRIBUTING.md` and `docs/CONVENTIONS.md` are read anyway when they exist) |
| `language.explain` | `English` | the language of everything you read: explanations, notes on the map, captions of the simulation, answers to `/village:ask`. Any language works |

### Repos

`repos` is a list. Each entry:

| Key | Required | Meaning |
|---|---|---|
| `name` | yes | a short name, used on the map's lanes and in messages |
| `path` | yes | the folder, relative to the main repo (`"."` for itself) or absolute |
| `access` | yes | always `read`: Village only reads. Projects set up by 0.12 or earlier may say `write`; it is treated the same |

Add a repo with `/village:init`, or let `/village:explain` ask for its folder when a flow reaches it. See [Several repos](several-repos.md).

Keys left by Village 0.12 and earlier (`style`, `mode`, `feature_branch`, `limits`, `git`, `scope`, …) are ignored.

## Environment variables

| Variable | Meaning |
|---|---|
| `VILLAGE_PORT` | the dashboard hub's port (default `7788`) |
| `VILLAGE_HOME` | where the token, hub log and project registry are kept (default `~/.code-village`) |
