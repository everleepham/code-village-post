---
description: Ask the Village explainer a question about what the agents did and why. Answers in the project's explanation language (language.explain in project.json, English by default), grounded in the diff and records, and saves the Q&A to .code-village/qa-log.md.
argument-hint: "<your question>"
disable-model-invocation: true
---

# /village:ask

The human's question: `$ARGUMENTS`

1. If the question is empty, ask the human what they want to know, and stop.
2. Read `.code-village/state.json` to know the task, the current phase and step.
3. Delegate to the `village:explainer` agent with `MODE: answer`, the explanation language (`language.explain` from `.code-village/project.json`, `English` if missing), the question, the current step, and the paths of the records in `.code-village/` (brief, interrogation, plan, steps, reviews, evaluation).
4. Show the explainer's answer to the human as is.
5. Append to `.code-village/qa-log.md`:
   ```
   ## <ISO time> · <phase> · step <n>
   **Q:** <question>
   **A:** <answer>
   ```
6. Add a log line to `state.json` (`{"t": now, "agent": "explainer", "msg": "answered a question"}`).
