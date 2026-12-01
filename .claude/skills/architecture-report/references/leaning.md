# Phase 5 — Judge your own work and lean it

The first design already has nothing idle: everything is used. This pass asks a harder
question: **used, yes — but does it need to exist on its own?** The aim is less code to
write, read and maintain, with the *same* capabilities.

Switch roles. You are no longer the author; you are the reviewer who will have to maintain
this and who is suspicious of every box. Having thought about something for a long time is
not an argument for keeping it.

## Two rules that don't bend

1. **No resource is lost.** Every requirement, scenario and ADR of the first pass is still
   covered. `check` compares with `design-pass1.json` and fails if one disappears.
2. **No responsibility gets mixed to save a file.** Merging two things with different
   reasons to change makes the count smaller and the design worse. Single Responsibility
   beats box count.

## Method

Run `report.py lean` and go through its list, then through **every** class, public method,
optional parameter, error type, layer, pattern and setting, even those not listed.

| Question | If the answer is… | Then |
|---|---|---|
| Which requirement or scenario fails if it's gone? | none | **remove** |
| Is it needed, or just good to have? | good to have | **remove**, note it in section 11 as an extension point with its trigger |
| Could it be a method, function or parameter of something that exists? | yes, and they change for the same reason | **merge** |
| Does it only forward to another? | yes | **merge** into the one that does the work |
| Does the language, framework, library or project already do it? | yes | **remove**, use that |
| Is the interface justified by a second implementation, or by a slow/paid/external/random dependency? | no | **remove** the interface, keep the class |
| Do two error types lead the caller to the same action? | yes | **merge** |
| Has anyone a reason to change this setting? | no | make it a constant |
| Would the next likely change be harder without it? | yes, and the change is likely *and* near | **keep**, say which change |
| Would testing need network, money or time without it? | yes | **keep** |

Weigh in both directions: what is saved (files, names, lines, jumps when reading) against
what is paid (mixed reasons, longer classes, harder test). When it is a close call, choose
fewer elements if separating later is a small local change; keep the separation if undoing
the merge later would touch many places. That is the reversible-first rule: code that is
easy to split later doesn't need to be split now.

Not everything must shrink. If an honest look finds nothing to cut, say so and keep the
verdicts; cutting for show is the same vanity as adding for show.

## Record it

- Each element that left or was questioned seriously goes to `leaning`: `removed`,
  `merged` (with `into`) or `kept`, with the reason specific to this design. A long list of
  trivial `kept` entries is noise; keep the ones a reader would also question.
- Each remaining class gets `keep_because`: what would get worse if it were merged into
  its closest neighbor. Write it after trying the merge in your head.
- Update flow `implemented_by`, `used_by`, `handled_by`, sequences and ADR elements that
  pointed to what moved. `check` will list them.

Then do one more round on the smaller design: a merge often reveals another. Stop when a
round changes nothing. Finally redo the data trace of phase 4 on the lean design: merges
are where an argument or a return silently disappears.
