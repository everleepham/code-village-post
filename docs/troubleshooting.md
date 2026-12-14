# Troubleshooting

## I don't know what to type next

```text
/village:status
```

It ends with the **Next** card: the exact command for where you are. Each new Claude Code session in a Village repo also opens with a one-line reminder.

## "Village is not set up in this repo"

Run `/village:init` in that repo. Only want explanations? `/village:explain <what>` works without it.

## Village could not create my feature branch

Usually the repo is marked `read` in `.code-village/project.json`, so Village may not change it, not even to create a branch. Either:

- run `/village:mode`, pick a writing way, and say which repo Village may change; or
- create it yourself, as the Next card shows: `git switch -c feature/<project> <base branch>`.

Uncommitted and untracked files simply come along to the new branch.

## "The tree is not clean" when a task starts

`/village:start` needs every `write` repo clean (apart from `.code-village/`) so that the task branch starts from a known state. Commit or stash your changes, then start again.

## The dashboard shows an old version

The hub runs in the background for up to 8 idle hours. After an update the first Village command replaces it, unless a letter is waiting (it switches once you answer). A hub from 0.9.0 or earlier must be stopped once:

```bash
pkill -f "village.*server/hub.py"
```

Then run `/village:dashboard`. See [Check the version](install.md#check-the-version).

## The dashboard link does not open

- Run `/village:dashboard` again: it starts the hub if it stopped, and prints a fresh link with the token.
- Another program uses port 7788? Set `VILLAGE_PORT` to another port before starting Claude Code.
- Look at `~/.code-village/hub.log`.

## I stamped a letter, but nothing happens

Claude stops waiting after about 15 minutes (5 in light mode) to save usage. Send any message in the chat, for example `go`: it picks up your stamp.

## Claude refuses to edit a file

Read the reason; the [safety rules](safety.md) explain each one:

- *"…is read-only in .code-village/project.json"*: the repo is marked `read`.
- *"…outside every repo listed…"*: the file is in a repo Village does not know. Add the repo to `repos`, or set `scope.block_outside_repos` to `false`.
- *"/village:explain only explains…"*: this session is in the middle of an explanation. Let it finish; other sessions are not affected, and a forgotten lock lapses after 2 hours.
- During a task, your main session may only write records: ask for changes through the letter instead.

## "PreToolUse:Bash hook failed"

Village's safety guard runs before every command. That message means it could not start, usually for one of two reasons:

- **Village was updated while this Claude Code session was open.** The session still points to the old version, which is gone. Restart Claude Code, and every other open session too.
- **Python 3 is missing or broken**, for example the `python3` stub on macOS before the Xcode Command Line Tools are installed. Run `python3 --version` in a terminal; [install Python](install.md#what-you-need) if it fails, then restart Claude Code.

Since 0.12.1 the guard says which one it is instead of failing, and never blocks a command because it could not start.

## Claude asks me before every command

The guard could not run its checks, usually because `python3` is older than 3.10 or missing. Install Python 3.10+ ([how](install.md#what-you-need)) and restart Claude Code. The message says the exact reason.

## A merge conflict stopped the task

Village never resolves conflicts silently: it aborts the merge, so your feature branch is unchanged, and lists the files that conflict. Usually your feature branch changed while the task ran. Merge the task branch yourself, `git merge --no-ff agent/<task-slug>` on your feature branch, and resolve the conflicts (Claude can help once the task is stopped with `/village:stop`).

## The task is stuck, or I want to start over

- `/village:stop` pauses it and keeps every record and commit.
- `/village:start --resume` continues.
- To abandon it for good: `/village:stop`, then switch back to your feature branch. The task branch `agent/<task-slug>` stays for reference; delete it yourself if you like.

## My explanation found nobody

The name in git can differ from the GitHub login. Try their name (`/village:explain what Alice Nguyen changed`) or their email. For older work add a time (`…in the last 90 days`). Commits in a repo that is not listed in `project.json` are not searched; see [Several repos](several-repos.md).

## It uses too much of my plan's usage

- Use [Write code fast](ways-of-working.md#write-code-fast) or [light mode](ways-of-working.md#light-mode).
- Answer letters while Claude is still waiting, so it does not stop and resume.
- `/compact` after a few steps is safe: Village keeps its own progress notes.

## Still stuck?

Open an issue on [GitHub](https://github.com/everleepham/code-village-post/issues) with the output of `/village:status` and the last lines of `~/.code-village/hub.log`.
