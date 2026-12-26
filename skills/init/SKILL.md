---
description: Set Village up in the current repo for explaining code - which other repos it may read (for flows and people's work across repos) and the language explanations are written in. Optional - /village:explain sets itself up the first time.
argument-hint: "[other repo folders...]"
disable-model-invocation: true
---

# /village:init — set Village up here

Be short. Village only **reads** code; every repo is read-only, and nothing in them changes.

`N="${CLAUDE_PLUGIN_ROOT}/tools/next_steps.py"`

1. `python3 -c "import sys; print(sys.version.split()[0])"` must print 3.10 or newer. If not, say in two lines that Village needs Python 3.10+, with the fix: macOS `brew install python` or python.org; Windows python.org or the Microsoft Store (tick "Add python.exe to PATH"); Linux `sudo apt install python3`. Then: restart Claude Code. Stop.
2. `git rev-parse --show-toplevel` must work; otherwise say "Open Claude Code inside a git repo and run /village:init there." and stop.
3. Ask both at once, with the AskUserQuestion tool when it is available:
   - **Other repos**: "Do the flows you want explained go through other repos (a service this one calls, a worker, a shared library)? Give their folders, for example ../inventory-worker, or No." `$ARGUMENTS`, if given, already answers this.
   - **Language**: English (default), Tiếng Việt, Français, or another.
4. `python3 "$N" setup --language "<language>"`, then `python3 "$N" add-repo <folder name> <folder>` for each other repo, then `python3 "$N" language "<language>"` if Village was already set up.
5. Your whole final message: one line, "Village is set up.", and the output of `python3 "$N" show` in a code block, unchanged.
