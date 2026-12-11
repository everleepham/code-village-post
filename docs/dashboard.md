# The dashboard

```text
/village:dashboard
```

It prints a private link to the dashboard in your browser. The dashboard costs **no tokens**: it runs in your browser, served by a small local Python program. Claude never sees it. Everything it does can also be done in the chat.

## The shelf of snow globes

![The shelf of snow globes](shelf.png)

One **snow globe** per project. Snow falls harder in the globe that has a letter waiting for you. Click a globe and the camera flies inside, to an **origami post office**: seven paper counters (one per agent) around the post office, your desk in front.

![Inside a globe](dashboard.png)

- Counters light up while their agent works, and paper cranes carry each letter from counter to counter and finally to your desk.
- The letter lands in the panel on the right. Stamp it **APPROVED**, **RETURN TO SENDER** (with a note), **REVERT**, or at the end **MERGE**. The rubber stamp comes down on the envelope and it flies off to the next counter.
- The route of postage stamps along the bottom shows where the task is; the side shows the scores, delivered letters and every record.

Every project is its own globe, so two projects can run side by side.

### The paper view

No WebGL, reduced motion turned on, or you prefer flat pages? The **paper view**, a cut-paper diorama of the same post office, opens instead. One button switches between the two. The 3D library (three.js, MIT) ships with the plugin, so the dashboard works offline.

## The help desk

Under every letter there is a help desk. Ask anything about the letter, and the explainer answers right there, in your explanation language. See [The help desk](letters.md#the-help-desk).

## The code map

![The code map: the code on the left, the parts the task touches on the right](code-map.png)

Press **Code map** in either view for a split screen: the code on the left, a small network of the parts of your codebase that this task touches on the right.

- The context agent draws the parts it found (labels of three words at most, one short line each), the planner adds the parts the plan will create as dashed outlines, and the coder fills them in as each step lands. Parts that were already there never move; new ones attach next to what they connect to.
- **Red**: new in this task. **Red outline**: changed by this task. **Other colours**: added by earlier tasks, one colour per task. **Dashed**: planned, or outside the project.
- Click a part to see its files. Parts this task added or changed open on the **diff** against the feature branch; the rest open on the whole file. Secret files (`.env`, keys, credentials) are never shown.
- **This task only** fades everything not next to the task. **Replay growth** rebuilds the map task by task. The legend folds away and remembers it.

The map is kept in `.code-village/map.json` and grows across tasks. The handover puts this task's part of it in a Mermaid diagram.

## The explain view

`/village:explain` opens its own map, with the explained part in teal and a panel on the technology behind it. See [Explain only](explain.md#what-you-get).

## Private by design

- The hub listens on `127.0.0.1:7788` only. Change the port with the `VILLAGE_PORT` environment variable.
- Every request needs a per-user token, stored in `~/.code-village/token`, and the hub checks the `Host` header. Other web pages cannot read your projects or stamp a letter.
- The link `/village:dashboard` prints carries the token once; the page removes it from the address bar.
- The hub stops by itself after 8 idle hours. Its log is `~/.code-village/hub.log`.

## Run the hub yourself

```bash
VILLAGE_PORT=7790 python3 server/hub.py    # the link is printed on stderr
```

The [hub API](https://github.com/everleepham/code-village-post/blob/main/ui/README.md) is documented with the dashboard code.
