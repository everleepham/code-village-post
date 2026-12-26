# The dashboard

```text
/village:dashboard
```

It prints a private link to the dashboard in your browser. The dashboard costs **no tokens**: it runs in your browser, served by a small local Python program that only reads. Claude never sees it.

## Your explanations

![The dashboard: one card per project, its explanations newest first](dashboard.png)

The dashboard opens on a list: one card per project, with the repos it covers and its explanations, newest first. Each explanation shows what you asked, who it is about, and a tag for what was explained (their work, a pull request, commits, a part of the code, a flow). One that is still being written says so.

Click an explanation to open it. **← All explanations** (or Esc) takes you back. The list refreshes by itself, so a new explanation appears as soon as Village starts writing it. **Night** switches to a dark theme and remembers it.

## The map

![A flow across three repos, one lane per repo](explain-flow.png)

An explanation opens on its map: the code on the left, a small network of the parts around the explained code on the right.

- **Teal** is the explained part: filled when it is new, outlined when it was changed. Grey parts are the code it uses and the code that uses it.
- **Click a part** to read its note and its code. A part that was changed opens on the **diff of the explained commits only**; the rest open on the whole file. Secret files (`.env`, keys, credentials) are never shown.
- **Their part only** fades everything not next to it.
- A **flow** gets one lane per repo, plus a lane for brokers, databases and outside services, with the steps numbered on the lines in the order they happen.
- The **technology panel** in the corner explains the technology behind the code and marks with ✓ the features this code uses. Click a feature to fade the parts that do not use it.
- **Overview** shows the full written explanation.

See [Explaining code](explain.md#what-you-get) for what each part of an explanation holds.

## The anatomy

![The anatomy: one card per file, its functions, interfaces and structs, and how they call each other](anatomy.png)

The map shows the big parts. **Anatomy** opens them up: press it above the map to see the functions, methods, interfaces, structs and classes inside, and how they connect.

- **One card per file**, listing its symbols with their line numbers. A badge says what each one is: **fn** function or method, **I** interface, **S** struct, **C** class, **T** type.
- **Arrows** between them: a solid line **calls** (labelled with the method when the call goes through an interface, for example `Decrement()`), a dashed teal line **implements**, a dotted line **uses** (a field or parameter of that type). Callers sit on the left, what they call on the right; an interface sits left of the structs that implement it.
- **Hover a row** to light up its links and the symbols at the other end; everything else fades.
- **Click a row** to open its file on the left at that line, with the whole function highlighted, its signature and a short note.
- Symbols added or changed by the commits being explained are marked **new** or **changed**.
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

Every symbol and line comes from the code itself. A small parser reads Python exactly, and Go and TypeScript or JavaScript carefully. The explainer only chooses which symbols matter and checks the links, so nothing on the anatomy is made up.

## Private by design

- The hub listens on `127.0.0.1:7788` only. Change the port with the `VILLAGE_PORT` environment variable.
- Every request needs a per-user token, stored in `~/.code-village/token`, and the hub checks the `Host` header. Other web pages cannot read your projects.
- The link `/village:dashboard` prints carries the token once; the page removes it from the address bar.
- The hub stops by itself after 8 idle hours. Its log is `~/.code-village/hub.log`.

## Run the hub yourself

```bash
VILLAGE_PORT=7790 python3 server/hub.py    # the link is printed on stderr
```

The [hub API](https://github.com/everleepham/code-village-post/blob/main/ui/README.md) is documented with the dashboard code.
