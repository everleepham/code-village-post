# Village documentation

*It takes a village to understand a codebase.*

Village is a Claude Code plugin for **beginners and junior developers** who need to understand code they did not write: the part a teammate just added, a pull request, a folder, or one whole flow across several repos. It is not built to make you faster. It is built to make you understand.

Point it at a part of the code in plain words. Village finds the code, explains it in your language, and draws it three ways:

| | What it shows |
|---|---|
| **The big picture** | the whole codebase at once: its parts, how they talk, and which flows to explain next |
| **The map** | where that part plugs into the rest of the code; for a flow, one lane per repo and numbered steps |
| **The anatomy** | its functions, interfaces and structs, and which calls which, in which file, at which line |
| **The simulation** | one real case played through the code, step by step, stopping where the code stops |

![The explain view: their part in teal, the technology panel in the corner](explain.png)

Village only reads. It never changes your code, and a hook makes sure of it.

## Where to go next

- New here? [Install](install.md), then the [Quick start](quick-start.md). It takes about five minutes.
- Everything `/village:explain` can do: [Explaining code](explain.md).
- Reading the map, the anatomy and the simulation: [The dashboard](dashboard.md).
- A flow that crosses repos? [Several repos](several-repos.md).
- Looking something up? [Commands](commands.md), [Configuration](configuration.md), [Records](records.md), [How it works](how-it-works.md).
- Something not working? [Troubleshooting](troubleshooting.md).

## Three promises

- **Nothing changes.** While Village explains, the guard refuses file edits and any git command that would change the repo, in that session. Village keeps its own notes in `.code-village/`, hidden from git.
- **Everything is explained in plain words.** Short sentences, real names and values, a **New words** box for every technical term. Any language you like.
- **Nothing is invented.** Every part on the map, every arrow in the anatomy and every step of a simulation is checked against a real line of code. If the code is missing something, Village says so.

Village used to write code too: plan, code, test and review in small steps. That workflow was removed in 0.13; the last version that has it is tagged `v0.12.2`.
