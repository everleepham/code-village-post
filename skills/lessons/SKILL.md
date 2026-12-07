---
description: Show and curate the team's lessons learned in .code-village/lessons.md - list them, remove or edit one, or promote one into the project rules.
argument-hint: "[list | remove L<n> | edit L<n> <new text> | promote L<n>]"
disable-model-invocation: true
---

# /village:lessons

Arguments: `$ARGUMENTS` (default `list`). File: `.code-village/lessons.md` (create it from `${CLAUDE_PLUGIN_ROOT}/templates/lessons.md` if missing).

- **list**: show the lessons as a compact table: id, seen, applies to, the sentence. Most-seen first. Then one line: how many came from the human, the reviewer and the evaluator.
- **remove L<n>**: delete that line. Do not renumber the others.
- **edit L<n> <text>**: replace the sentence, keep the id and metadata, and reset `seen` to ×1 only if the meaning changed.
- **promote L<n>**: move the sentence into the first file of `rules_files` (normally `.code-village/rules.md`) under the section it fits, then remove it from `lessons.md`. Rules are for things the team wants always; lessons are for things learned along the way.

Show the changed line(s) after any edit. Only touch these two files.
