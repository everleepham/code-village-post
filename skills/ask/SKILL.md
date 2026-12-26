---
description: Ask the Village explainer a question about the code or about an explanation - how a part works, why it was written this way, what a function does. Answers in the project's explanation language, from the code and the explanations, citing files and lines.
argument-hint: "<your question>"
disable-model-invocation: true
---

# /village:ask

The question: `$ARGUMENTS`

1. Empty question: ask what they want to know, and stop.
2. No `.code-village/project.json`: run `python3 "${CLAUDE_PLUGIN_ROOT}/tools/next_steps.py" setup --language "<the language the question is written in>"` and go on.
3. Delegate to the `village:explainer` agent with `MODE: answer`, the explanation language (`language.explain` in `.code-village/project.json`, `English` if missing), the question, and the explanations it may draw on: `python3 "${CLAUDE_PLUGIN_ROOT}/tools/explain.py" list` (the newest one first if the question seems to be about it).
4. Show the answer as it comes back.
5. Append to `.code-village/qa-log.md`:
   ```
   ## <ISO time>
   **Q:** <question>
   **A:** <answer>
   ```
