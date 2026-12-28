# Quick start

Five minutes from install to your first explanation. You need Village [installed](install.md).

## 1. Open Claude Code in your repo

```bash
cd path/to/your-repo
claude
```

## 2. Ask about a part of the code

```text
/village:explain the big picture
```

New to the codebase? That is the best first command: the parts of every repo, how they talk, where to start reading, and which flows to explain next. Then go one level down:

```text
/village:explain the part @alice just added
/village:explain PR #123
/village:explain src/payments
/village:explain how retries work
/village:explain the sync inventory flow
```

The first time, Village sets itself up in that repo without questions: it creates `.code-village/` for its records and hides it from git on your machine only (through `.git/info/exclude`, so your `.gitignore` is unchanged). Nothing else in the repo changes.

What you get back in the chat:

1. **One line** saying what was found, for example `shop-api: 3 commits by Alice Nguyen, 4 files, +120 −8`.
2. **In short**: what it is and why it matters, in a few lines, with a Mermaid diagram.
3. **A dashboard link** that opens the explanation with its map.

See [Explaining code](explain.md) for everything you can ask.

## 3. Open the map, the anatomy and the simulation

Click the link, or type:

```text
/village:dashboard
```

The dashboard lists your explanations. Click one to open its **map**: their part in teal, the rest of the code in grey. Click any part to read its code. Press **Anatomy** to see the functions and who calls whom, then **▶ Simulate** to watch one real case run through them. See [The dashboard](dashboard.md).

## 4. Ask a follow-up

```text
/village:ask why does the consumer ack before saving?
```

The explainer answers from the code, in your language, and points to the lines it used.

## Optional: set up several repos or a language

```text
/village:init
```

It asks which other repos a flow may go through (read-only) and which language you want the explanations in, then shows a **Next** card:

```text
Village 0.13.0 · shop-api, inventory-worker
Next, ask about any part of the code:
  /village:explain the big picture       (new here? start with this)
  /village:explain the part @<github login> just added
  /village:explain the <name> flow        (follows it across your repos)
  /village:explain <folder or file>
Then: /village:ask <question> · /village:dashboard for the maps
```

Each new Claude Code session in a Village repo also starts with a one-line reminder of what to type.
