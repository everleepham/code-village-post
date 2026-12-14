# Install and update

## What you need

- **Claude Code**, in a terminal or an editor.
- **git**, and a git repo to work in.
- **Python 3.10 or newer**, runnable as `python3`. The safety guard and the dashboard run on it. Nothing else: Village uses only the Python standard library.

Check Python with `python3 --version`. If it is missing or too old:

| System | How to get it |
|---|---|
| macOS | `brew install python`, or the installer from python.org |
| Windows | python.org or the Microsoft Store; tick **Add python.exe to PATH** |
| Linux | `sudo apt install python3` (or your distribution's package) |

Restart Claude Code after installing it.

> **Why Python matters.** Without Python the guard cannot run, and Claude Code does not block on a hook that cannot run, so the safety rules would be off. Claude Code shows a warning at start-up when Python is missing. With a Python that is too old, the guard asks you before every command and file change instead.

## Install

Type these in Claude Code:

```text
/plugin marketplace add everleepham/code-village-post
/plugin install village@code-village-post
```

On Claude Code 2.1.275 or later you can do it in one step: `/plugin install village --marketplace everleepham/code-village-post`.

Then open Claude Code in your repo and continue with the [Quick start](quick-start.md).

## Update

```text
/plugin marketplace update code-village-post
```

Then open `/plugin`, choose **village** and update it. If no update is offered, uninstall it and run `/plugin install village@code-village-post` again. **Restart Claude Code, and every other Claude Code session you have open**: a session opened before the update still points to the old version, and its safety guard cannot run there.

The dashboard runs in a small background program, the **hub**, which lives for up to 8 idle hours. After an update, the first Village command replaces the old hub with the new one, unless a letter is waiting for you on the dashboard: then it switches once you answer it.

A hub from **0.9.0 or earlier** cannot be replaced this way. Stop it once in a terminal:

```bash
pkill -f "village.*server/hub.py"
```

## Check the version

- **The plugin:** `/plugin` lists it with its version. `/village:status` and the reminder at the start of each session also show it, for example `Village 0.10.2 · Explain only · automation`.
- **The hub** (the dashboard), in a terminal:

  ```bash
  curl -s -H "X-Village-Token: $(cat ~/.code-village/token)" http://127.0.0.1:7788/api/health
  ```

  It prints something like `{"ok": true, "version": "0.10.2", "busy": false}`. No answer means the hub is not running; the next Village command starts it.

## Uninstall

Open `/plugin`, choose **village** and uninstall it. Your records stay in each repo's `.code-village/` folder; delete that folder if you no longer want them. The token and hub log are in `~/.code-village/`.

## Explanation language

Agents always work in English among themselves. What *you* read (answers, step explanations, the handover, explanations of code) is in the **explanation language**: English by default. `/village:init` asks for it, any language works, and you can change it later in `.code-village/project.json`:

```json
"language": {"explain": "Tiếng Việt"}
```
