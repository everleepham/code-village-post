# Village

*It takes a village to understand a codebase.* · [Website](https://everleepham.github.io/code-village-post/)

A Claude Code plugin for **beginners and junior developers** who join a codebase and need to understand it: the part a teammate just added, a pull request, a folder, or one whole flow across several repos.

Point Village at a part of the code in plain words. It finds the code, explains it in your language, and draws it: a **map** of where that part plugs in, an **anatomy** of its functions, interfaces and structs and how they call each other, and a **simulation** that plays one real case through the code, step by step. Village only reads. It never changes your code.

![The explain view: their part in teal, the technology panel in the corner](docs/explain.png)

## Install

```text
/plugin marketplace add everleepham/code-village-post
/plugin install village@code-village-post
```

Needs Python 3.10+, runnable as `python3`. No other dependencies.

## Use

```text
/village:explain the big picture               # new here? the whole codebase, and what to explain next
/village:explain the part @alice just added
/village:explain PR #123
/village:explain src/payments
/village:explain the sync inventory flow      # one flow, across every repo it touches
/village:ask why does the consumer ack before saving?
/village:dashboard                             # every explanation, with its map, anatomy and simulation
```

`/village:explain` works in any git repo with no setup: the first time, it sets Village up for that repo, without questions. Run `/village:init` instead if you want to list other repos a flow goes through, or pick the language of the explanations (English by default; any language works).

## What you get

- **The big picture:** every repo's parts on one map, one lane per repo, where each program starts in teal, and 3 to 6 flows worth explaining next, each with the command to type.
- **In the chat:** one line saying what was found (`shop-api: 3 commits by Alice Nguyen, 4 files`), a short explanation and a Mermaid diagram.
- **The map:** the code around that part, with their part in teal. Click a part to read its note and its code; a part they changed opens on the diff of their commits only. A flow gets one lane per repo and numbered steps.
- **The anatomy:** the functions, methods, interfaces and structs inside, and which calls which, in which file, at which line.
- **The simulation:** press **▶ Simulate** to watch one real case move through the code. Each step lights up the part that acts and jumps to its line. If the code is missing a part (a consumer nobody wrote yet), the simulation stops there and says so. Village never invents code that is not there.
- **The technology panel:** what the technology behind it is (NATS JetStream, Postgres, Redis, …) and which of its features this code uses.

![Simulate: one real case, step by step](docs/simulate.png)

## Read only, enforced

While an explanation is being written, a hook refuses any change to the repo: no file edits outside Village's own records, and only git commands that read (`log`, `show`, `diff`, `blame`, …). Another Claude Code session working on the same repo is not affected. Village keeps its records in `.code-village/`, which it hides from git through `.git/info/exclude`.

## Learn more

- [Documentation](https://everleepham.github.io/code-village-post/docs/) (also readable here in [`docs/`](docs/README.md)): install, quick start, explaining code, the dashboard, several repos, commands, configuration, troubleshooting
- [Acceptance test](docs/TESTING.md)
- [Dashboard and hub API](ui/README.md)
- Village used to write code too. The last version that did is tagged [`v0.12.2`](https://github.com/everleepham/code-village-post/tree/v0.12.2).

## Develop

```bash
python3 -m unittest discover -s tests -v   # the browser test runs if Playwright is installed
claude plugin validate .
```

## License

[MIT](LICENSE)
