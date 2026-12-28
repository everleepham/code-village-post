# Acceptance test in Claude Code

The automated tests cover the guard hook, the hub, the tools and the dashboard in a browser. This checklist covers what only a real Claude Code session can show: the explainer reading real code. Use a repo of yours with commits from more than one person, and, for the flow section, two or three related repos. It takes about 30 minutes.

## Setup
- [ ] `/plugin marketplace add everleepham/code-village-post`, then `/plugin install village@code-village-post`, then restart Claude Code.
- [ ] A new session in a repo without Village shows nothing from Village. (To see the safety net, temporarily run Claude Code with a `PATH` that has no Python: a warning appears at start-up.)

## The big picture
- [ ] `/village:explain the big picture` in a repo with a few folders (and, if you have them, the other repos listed). The map has one lane per repo and one for what is outside the code; where each program starts is in teal on the left; parts have plain names, not folder names.
- [ ] The explanation starts with **Explain next**: 3 to 6 flows, each with a `/village:explain the … flow` command and a **Copy** button. Copy one and run it: it explains that flow.
- [ ] There is no **Anatomy** button on the big picture, and it is listed first on the dashboard.

## A person's work
- [ ] Run `/village:explain the part @<their login> just added`. Village sets itself up without questions: `.code-village/project.json` exists, `.code-village/` is listed in `.git/info/exclude`, and `git status` is clean.
- [ ] Claude names the commits it found (`<repo>: N commits by <name>, M files`) and asks nothing else unless nobody matches.
- [ ] The chat shows **In short**, a Mermaid diagram and a dashboard link.
- [ ] The link opens the map with their part in teal, connected to the rest, and the technology panel in the top corner. Click a teal part: its note and a diff of only their commits. Click a feature in the panel: parts that do not use it fade.
- [ ] **Overview** shows the full explanation in your explanation language, with **Sources** as `repo/path:line`.

## Anatomy and simulation
- [ ] Press **Anatomy**: one card per file, with functions, interfaces and structs and arrows between them. Click a row: the code opens at that line. What their commits added is marked **new**.
- [ ] Press **▶ Simulate**: each step lights up a part, a caption says what happens, the code jumps to the line. Step back, pause, step forward, play again.
- [ ] Explain a part where the code is visibly incomplete (a message published but never consumed): the simulation ends at **the code stops here**, naming what is missing, and nothing is invented for it.
- [ ] `/village:explain simulate` on an explanation without a simulation adds one without redoing the rest.

## Read only
- [ ] While an explanation runs, ask Claude to edit a file, commit, or `git stash`: refused, with "/village:explain only explains". `git log` and `git blame` work.
- [ ] In a second Claude Code session on the same repo, editing and committing work during that time.
- [ ] After the explanation finishes, editing works in the first session again.

## A flow across repos
- [ ] `/village:init`: add the other repos and pick a language. The Next card lists every repo.
- [ ] `/village:explain the <name> flow` for a flow that crosses them. The map has one lane per repo, numbered steps in the order the flow runs, and only parts of that flow (plus a few grey neighbours). Each part opens its file from its own repo. The explanation's steps match the numbers on the map, in the language you picked.
- [ ] If the flow reaches a repo that is not listed, Village asks for its folder and adds it read-only.

## Questions and the dashboard
- [ ] `/village:ask <a question about the flow>`: the answer cites `repo/path:line` and is added to `.code-village/qa-log.md`.
- [ ] `/village:dashboard`: the list shows each project with its explanations, newest first. Click one to open it; **← All explanations** goes back. **Night** switches the theme and remembers it.
- [ ] Open a new Claude Code session in the repo: a one-line Village reminder appears.

Report anything that differs, with what you typed and the relevant `.code-village/explain/<slug>/` files.
