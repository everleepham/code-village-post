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

## The anatomy

![The anatomy: one card per file, its functions, interfaces and structs, and how they call each other](anatomy.png)

The code map shows the big parts. **Anatomy** opens them up: press it above the map to see the functions, methods, interfaces, structs and classes inside, and how they connect.

- **One card per file**, listing its symbols with their line numbers. A badge says what each one is: **fn** function or method, **I** interface, **S** struct, **C** class, **T** type.
- **Arrows** between them: a solid line **calls** (labelled with the method when the call goes through an interface, for example `Decrement()`), a dashed teal line **implements**, a dotted line **uses** (a field or parameter of that type). Callers sit on the left, what they call on the right; an interface sits left of the structs that implement it.
- **Hover a row** to light up its links and the symbols at the other end; everything else fades.
- **Click a row** to open its file on the left at that line, with the whole function highlighted, its signature and a short note.
- Symbols added or changed by the task (or by the commits being explained) are marked **new** or **changed**.
- Clicked a part on the map first? The anatomy opens on that part and what it touches. The menu at the top switches between parts.

### Simulate

![Simulate: the run stops at the stream, because nothing in the code reads it](simulate.png)

Press **Anatomy**, then **▶ Simulate** to watch one real case run through the code, step by step: for example, from the moment the app connects to NATS, to the stream being created, to an order being published.

- Each step lights up the part that acts. A token carrying what travels (`Order A-1001`, `orders.created`) moves along the arrow to the next part.
- A caption says what happens in plain words, and the code on the left jumps to that line.
- **⏮ ⏸ ⏭** step back, pause and step forward; **↻** plays it again; **✕** closes it. With reduced motion turned on, the token jumps instead of moving.
- Things **outside the code** (a NATS server, a stream, a subject, a table) sit on their own dashed card. Each one comes with the line of code that uses it.
- **No button?** The explanation was made before simulations existed (0.12.0), and the bar says *No simulation yet* with the command to type: `/village:explain simulate <slug>`. It adds the anatomy and a simulation to that explanation without redoing it. `/village:explain simulate` alone works on the newest explanation.
- **Nothing is invented.** A simulation only uses parts that exist in the code: every call is a real call, and every service has its line. If the case would go on but the code does not (a message is published but nothing consumes it), the run ends with a red **the code stops here** that says what is missing, and nothing is added for it.

Every symbol and line comes from the code itself. A small parser reads Python exactly, and Go and TypeScript or JavaScript carefully. The agents only choose which symbols matter and check the links, so nothing on the anatomy is made up. In Write code + explain, the explainer draws the anatomy of what the task changed at handover; `/village:explain` always draws one.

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
