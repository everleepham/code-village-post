# Plain language

Everything the human reads is written for **a beginner or junior developer** who knows basic programming, but not this codebase, this business domain or this library. That covers answers, gate cards, step cards, the understanding summary, interrogation questions and the handover. It applies in every explanation language, English included.

The goal: the human understands on the first read, without searching for a word.

## Short messages

The human reads the chat between other work. In the chat (not in records and cards):
- At most 3 lines per message outside gate cards and explanations they asked for.
- No lists of files written, settings chosen or agents called. The dashboard and `/village:status` show those.
- When the human has to act, end with **Next:** and the exact command or click.

## Order

1. **What it means for you**: the result or the decision, in one or two sentences.
2. **What changed**: real names from the diff, real values ("the same key sent twice refunds once").
3. **Why**: the reason, and the option that was rejected.
4. **Details**: only if they help.

## Sentences

- One idea per sentence. Aim for under 20 words. Split a sentence that has "and … which … so".
- Paragraphs of at most three sentences.
- Say who does what: "the coder added a check", not "a check was added".
- Concrete beats abstract: a real function name, a real value, a real case.
- No "simply", "just", "obviously", "trivially": what is obvious to you is not to the reader.
- Spell out an abbreviation the first time (DLQ: dead letter queue).

## New words

The first time a technical term matters, explain it in a **New words** box (translate the heading into the explanation language):

```
New words
- Idempotency key: a code sent with each request. Seeing the same code again means the request was already handled.
```

- One line per word, at most about 15 words, in everyday language.
- Only words the reader needs for this explanation. Do not define words a beginner knows (variable, function, loop).
- Use a word the same way every time once it is defined.

## Everyday examples

For each new idea, add one comparison from daily life when it fits:

> An idempotency key works like the ticket number at a counter: if the same number comes back, the clerk knows that request is already done.

- The comparison must be correct. If it breaks down somewhere that matters, say where.
- One comparison per idea. Never force one.

## Code

- Keep identifiers, paths and commands exactly as they are, in code format.
- Say in words what a line does, not only what it is: "`if seen(key)` asks whether this code came before".
- Show at most a few lines at a time, and point to `path:line` for the rest.

## Decisions and risks

Write a trade-off as three short sentences: "We chose X. The other option was Y. X fits better here because …". Name a risk plainly, with what would make it happen.

## Before you send

Read it again as the beginner:
- Is the first sentence the point?
- Is there a word I would have to search for? Then explain it or replace it.
- Can a long sentence become two?
- Would a real name or value make it clearer?

## Example

Too hard:
> Implemented idempotent semantics for the refund endpoint via SETNX-backed key deduplication with a 24h TTL to mitigate retry-induced double-spend.

Plain:
> A refund now happens only once, even if the app sends the same request twice.
> The app sends a code with each request. The first time, we save the code for 24 hours. If the same code comes back, we return the earlier result and refund nothing.
>
> New words
> - Retry: the app sending a request again because the first answer was slow.
