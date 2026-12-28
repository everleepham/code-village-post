# Explaining code

`/village:explain` is the heart of Village. Point it at a part of the codebase in plain words, and Village explains it with its own map, an anatomy of its functions, a simulation and a panel on the technology behind it. It only reads: it never changes code.

![The explain view: their part in teal, the technology panel in the corner](explain.png)

It works in any git repo: if Village is not set up yet, it sets the repo up without questions.

## What you can ask for

| You write | Village explains |
|---|---|
| `/village:explain the big picture` | the whole codebase: its parts, how they talk, where to start reading, and which flows to explain next |
| `/village:explain the part @alice just added` | what that person changed recently (their commits), in every listed repo |
| `/village:explain what Alice Nguyen did this week` | the same, by name and time |
| `/village:explain PR #123` | a pull request, fetched locally (needs a GitHub remote) |
| `/village:explain v1.2..HEAD` | a range of commits |
| `/village:explain src/payments` | a folder or file, as the code is today |
| `/village:explain how retries work` | an idea: Village finds the code for it |
| `/village:explain the sync inventory flow` | one flow from start to end, across repos |
| `/village:explain simulate [slug]` | adds the anatomy and a simulation to an explanation made before they existed |
| `/village:explain list` | the explanations made before |

**Finding a person.** A GitHub login is matched through the author's name, or the `<id>+<login>@users.noreply.github.com` email GitHub uses. If that finds nothing, Village looks the login up with `gh api users/<login>` to get the name. Names and emails work too. If nobody matches, it says so and asks; it does not guess.

**A pull request** is fetched into `refs/village/pr-<n>`, a local reference that does not touch your branches.

## What you get

1. **One line in the chat** saying what was found, for example `shop-api: 3 commits by Alice Nguyen, 4 files, +120 −8`.
2. **The explanation**, written by the explainer in your explanation language. The chat shows *In short*, a Mermaid diagram and a dashboard link.
3. **The explain view** on the dashboard, opened straight from that link.

### The map

A code map of the repo where **that part is teal**: new parts filled, changed parts outlined. It stays connected to the parts it uses and the parts that use it, so you see where it plugs in. Other parts are grey.

- Click a part to read its **note** (what it does, in one or two sentences) and its code. A part they changed opens on the **diff of their commits only**, not later work by others.
- **Their part only** fades everything not next to it.
- The menu at the top switches between every explanation you made; **← All explanations** goes back to the list.

### The anatomy

Press **Anatomy** above the map to open the explained part up: one card per file with its functions, methods, interfaces and structs, and arrows for who calls whom, which struct implements which interface, and which type uses which. What the explained commits added or changed is marked **new** or **changed**. Click a symbol to read its code at that line. Press **▶ Simulate** to watch one real case run through them step by step, stopping where the code stops. See [The anatomy](dashboard.md#the-anatomy) and [Simulate](dashboard.md#simulate).

### The technology panel

The panel in the top corner explains the **technology behind it** in plain words. In a library for NATS JetStream, for example, it says what JetStream is, lists its main features (streams, consumers, acknowledgements, max deliveries…) and marks with ✓ the ones the explained code uses.

Click a feature to read what it does: every part that does not use it fades. The panel folds away and remembers that.

### The overview

**Overview** shows the full explanation:

- **In short**: what it is and why it matters, in a few lines;
- **Who changed what**: commit by commit, in plain words;
- **How it connects**: to the rest of the code;
- **The technology behind it**;
- **Why it was probably done this way**, and the alternatives;
- **Worth checking**: risks, missing tests, open questions;
- **New words**, and **Sources** as `repo/path:line`.

## The big picture

New to a codebase? Start here:

```text
/village:explain the big picture
```

("overview", "the whole repo" and "where do I start" work too.) It covers every repo listed in `project.json`, as the code is today.

![The big picture: one lane per repo, where each program starts in teal, and the flows to explain next](overview.png)

- **A quick scan first.** Before reading anything, a small tool looks at every repo without a model: its folders and packages, which one imports which, where each program starts (`main`, a web server, a command), and the technologies its manifests and imports show. So the explainer reads only the files that say what each part is for (READMEs, entry points, routes), not the whole repo.
- **The map** has one lane per repo and one for what is outside the code (NATS, PostgreSQL, Stripe…). Where a program starts is in teal, on the left; what it uses sits to the right. The explainer gives each part a plain name, removes the noise, and adds what the scan cannot see: the message or HTTP call that joins two repos.
- **Explain next.** The overview ends with 3 to 6 flows worth understanding first, each with the command to type, for example `/village:explain the checkout flow`. They also sit at the top of the explanation on the dashboard, with a **Copy** button.
- **The written overview** says what the product does, lists the parts per repo, how they talk, and which files to open first, in order.

The big picture has no anatomy and no simulation: those belong to one flow. Explain a flow next to get them.

On the dashboard, the big picture is always listed first in its project.

## A flow across several repos

![A flow across three repos, one lane per repo](explain-flow.png)

Name a flow and Village follows it from start to end, through every repo listed in `.code-village/project.json`:

```text
/village:explain the sync inventory flow
/village:explain how an order reaches the warehouse
```

The explainer starts at the flow's entry point (a route, a button, a scheduled job, a consumer) and follows the calls. When the flow leaves a repo (an HTTP call, a published message, a shared table), it finds the receiving side in the other repos and keeps going until the flow ends. The map then holds **only that flow**:

- **one lane per repo**, plus one shared lane for brokers, databases and outside services;
- **the steps numbered on the lines** in the order they happen, so the flow reads left to right and steps down into the next repo;
- **a few grey neighbours** where the flow plugs into the rest.

Click a part to read its file in its own repo. The explanation walks the same numbered steps, says what travels between the repos (route, subject, main fields), which repo owns the data, and what happens when a hop fails or runs twice.

Every repo the flow passes through must be listed in `project.json`; read-only access is enough. If the flow reaches a repo that is not listed, Village asks for its folder and adds it as read-only. See [Several repos](several-repos.md).

A person's work across repos works the same way: `/village:explain the part @alice just added` looks in every listed repo, and each part's diff shows only the commits in its own repo.

## Ask a follow-up

```text
/village:ask why does the consumer ack before saving?
/village:ask what happens if the stock API is down?
```

The explainer answers from the code and from the explanations you already have, in your explanation language, and points to the lines it used as `repo/path:line`. If the answer is not in the code, it says so instead of guessing. Questions and answers are kept in `.code-village/qa-log.md`.

## Nothing changes, only in this session

While an explanation is being written, the guard refuses code edits, commits and new branches **in the Claude Code session that explains**. Other Claude Code sessions on the same repo keep working as usual.

- The lock lifts when the explanation finishes.
- A lock left by an interrupted explanation (you pressed Esc, say) lapses after **2 hours**.
- Claude Code older than 2.1.9 does not tell Village the session id; there the lock holds every session on the repo for at most **30 minutes**.

## Where explanations are kept

In `.code-village/explain/<slug>/`: what was selected (`selection.json`), the map, the technology panel, the notes and `explanation.md`. They stay there, and the dashboard lists them all, newest first. See [Records](records.md#explanations).
