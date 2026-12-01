# Phase 3 — Predict scenarios, edge cases and errors

A design that only serves the linear path is a draft. Here you try to break the flow on
paper, where it is free.

## Sweep each step

For every step and every arrow of the flow, go through these lenses. Most will not apply
to a given step; the point is to look.

| Lens | Ask |
|---|---|
| Emptiness | null, missing, empty string, only spaces, empty list, zero |
| Size | one, the maximum, one above it, huge, long text, deep nesting |
| Form | wrong type, wrong encoding, accents, emoji, line endings, unexpected field, partial data |
| Meaning | valid format but nonsense; contradictory; duplicated; out of order; hostile (injection) |
| Time | slow, never answers, answers late, expired, time zone, clock change |
| Outside | service down, refuses, limits, changes format, returns garbage, returns half |
| Repetition | run twice, retry after partial success, two at once, restart in the middle |
| Resources | no key, no permission, disk full, file open elsewhere, out of quota or money |
| Humans | wrong folder, wrong command, forgotten config, closes in the middle, reads only the last line |
| Change | second provider, second format, ten times the volume — for the *extension* section only, not for new code |

When a model or other non-deterministic service is part of the flow, also: refusal,
truncated output, valid shape with invented content, different answer for the same input,
endless correction loop, cost per attempt.

## Keep what matters

Each kept scenario becomes an entry with a `kind`:

- `main` — the normal paths;
- `alternative` — legitimate other paths, including those that come back;
- `edge` — limits and odd inputs that still have a right answer;
- `failure` — something goes wrong and the system must end well;
- `operational` — how people install, run, observe, stop, resume and test it.

At least one of each must be considered. Keep a scenario if it is likely, or expensive
when it happens, or if its right answer is not obvious. Drop the rest: a scenario that
would force code for something nobody will meet is how designs get fat. When likely but
deliberately not handled, keep it with the expected behavior stated ("fails with X") —
"fails clearly" is a valid design decision; "undefined" is not.

For each one write the **situation** concretely, the **expected** observable result, who
handles it (`handled_by`, filled in phase 4) and the `evidence`.

Then return to the flow and add the branches the scenarios revealed.

## Errors

Design errors from the caller's point of view: **one error type per different action the
caller takes**. If two types lead to the same reaction, they are one type with different
messages. For each: name, parent, when, action.

Decide and write in section 10:

- where each error is born, where it is translated (at the boundary with what you don't
  control, so that foreign exceptions don't travel through the design) and where it is
  finally turned into a message, code or response;
- what is retried, how many times, with which total limit; multiply nested retries and
  write the worst case;
- what state remains after each failure;
- that each failure is logged once, where it is born; which level shows what; where logs
  go; and what must never be logged (secrets, personal data, customer content);
- which fatal signals pass through untouched (interrupts).

Walk each `failure` scenario to its end: which message does the person see, and do they
know what to do next?
