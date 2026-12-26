# Troubleshooting

## I don't know what to type next

Each new Claude Code session in a Village repo opens with a one-line reminder. In short:

```text
/village:explain <what you want to understand>
/village:ask <question>
/village:dashboard
```

## "Village is not set up here yet"

`/village:dashboard` needs Village set up in the repo first. Run `/village:explain <what>`: it sets the repo up the first time, without questions.

## "Not a git repo"

Village explains git repos: it reads history to find someone's work and diffs. Open Claude Code inside the repo (or one of its folders), not in a parent folder.

## My explanation found nobody

The name in git can differ from the GitHub login. Try their name (`/village:explain what Alice Nguyen changed`) or their email. For older work add a time (`…in the last 90 days`). Commits in a repo that is not listed in `project.json` are not searched; see [Several repos](several-repos.md).

## "PR #123" did not work

A pull request is fetched from the GitHub remote of the repo. Check that `git remote -v` shows a GitHub URL and that `git fetch` works in a terminal. Without a remote, explain the branch or a range instead: `/village:explain main..feature/refunds`.

## There is no Simulate button

The explanation was made before simulations existed (0.12.0). The bar says *No simulation yet* with the command:

```text
/village:explain simulate <slug>
```

It adds the anatomy and a simulation to that explanation without redoing it. Without a slug it works on the newest one.

## The simulation stops early

That is on purpose. A simulation only plays what the code does. If a message is published but nothing in the listed repos consumes it, the run ends at a red **the code stops here** that says what is missing. If the missing part lives in a repo Village does not know, add that repo (`/village:init`) and run `/village:explain simulate <slug>` again.

## The dashboard shows an old version

The hub runs in the background for up to 8 idle hours. After an update the first Village command replaces it. A hub from 0.9.0 or earlier must be stopped once:

```bash
pkill -f "village.*server/hub.py"
```

Then run `/village:dashboard`. See [Check the version](install.md#check-the-version).

## The dashboard link does not open

- Run `/village:dashboard` again: it starts the hub if it stopped, and prints a fresh link with the token.
- Another program uses port 7788? Set `VILLAGE_PORT` to another port before starting Claude Code.
- Look at `~/.code-village/hub.log`.

## Claude refuses to edit a file

*"/village:explain only explains…"* means this session is in the middle of an explanation. Let it finish; other sessions are not affected, and a lock left by an interrupted explanation lapses after 2 hours (30 minutes on Claude Code older than 2.1.9).

Village never refuses anything outside an explanation.

## "PreToolUse:Bash hook failed"

Village's guard runs before every command. That message means it could not start, usually for one of two reasons:

- **Village was updated while this Claude Code session was open.** The session still points to the old version, which is gone. Restart Claude Code, and every other open session too.
- **Python 3 is missing or broken**, for example the `python3` stub on macOS before the Xcode Command Line Tools are installed. Run `python3 --version` in a terminal; [install Python](install.md#what-you-need) if it fails, then restart Claude Code.

Since 0.12.1 the guard says which one it is instead of failing, and never blocks a command because it could not start.

## It uses too much of my plan's usage

- Explain a smaller part: a folder instead of the whole repo, `this week` instead of `this year`.
- Ask follow-ups with `/village:ask`: it reuses the explanations you already have.
- `/village:explain list` shows what was explained before; reopen it on the dashboard instead of explaining it again.

## Still stuck?

Open an issue on [GitHub](https://github.com/everleepham/code-village-post/issues) with what you typed, what happened, and the last lines of `~/.code-village/hub.log`.
