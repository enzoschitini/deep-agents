# Phase 6 — Write the report

`content.html` holds the prose of the 16 sections, in this order, each as
`<section data-section="name"> ... </section>` with no nested `<section>`. Titles and
numbers are generated. Inside, write HTML fragments (`h3`, `p`, `ul`, `table`, `pre`) and
place generated parts with `{{placeholders}}`. The order is fixed because readers compare
reports; every section exists for every type. When one has little to say, say it in a line
(for a one-line maintenance, sections 7 to 9 may be a sentence each) — never pad.

Focus the effort: **architecture, flow, class diagram, classes, patterns and technical
decisions** are what the reader comes for.

| # | `data-section` | Must contain | Placeholders |
|---|---|---|---|
| 1 | `summary` | The problem in one or two sentences with the most important fact; the solution as 3–6 bullets; what does not change. Readable alone. | |
| 2 | `problem` | How it works today (or the need, if new), what goes wrong with evidence, the cause, limits of what was measured. Refactoring: table of pains with `file:line`. | `sources` |
| 3 | `objectives` | Goals, non-goals, anti-goals, restrictions; requirements; ADRs and how each is followed, conflicts; contract preserved and behavior changes. | `requirements`, `constraints` if any |
| 4 | `approaches` | 2–3 real ways per important decision: how it would be, wins, loses, verdict. Include the too-simple and the too-robust ones when they were real temptations. | |
| 5 | `architecture` | File tree with one line per file, layers and dependency rule, where things are assembled, technical decisions with reasons (libraries, formats, limits, numbers). | `layers` if any |
| 6 | `flow` | The flow drawing(s), table of what travels between steps, the analysis (cost points, commit points, state, concurrency), then all scenarios. | `flow:<id>` each, `scenarios` |
| 7 | `class-diagram` | One paragraph on how to read it and the idea that organizes it; the diagram; the reason for each relation. | `class_diagram`, `relations` |
| 8 | `classes` | Generated from the model; add before it only exceptions that apply to several classes. | `class_details` |
| 9 | `interactions` | Sequences for the main path and intricate cases, and what to notice in each. | `sequence:<id>` each |
| 10 | `errors` | Hierarchy, where errors are born, translated and shown; retry limits and worst case; failure table; log levels, destination, what is never logged. | `errors` if any |
| 11 | `usage` | Commands and code to use it, exactly as typed, from which folder, with cost; how to test each part and the whole; "I need… → I do… → I don't touch…" table of extensions. | |
| 12 | `standards` | The rules the code must follow and how to verify each. | |
| 13 | `patterns` | Patterns used and rejected with reasons; then the leaning: what the second pass changed. | `patterns_used`, `patterns_discarded`, `leaning` |
| 14 | `plan` | Ordered steps, each small, with its delivery and its verification; what is recorded before starting so that equivalence can be proved; an empty "Result" to be filled after implementation. | |
| 15 | `to-check` | Numbered decisions made on the user's behalf, most consequential first: the choice, the alternative, what changes. ADR conflicts and assumptions to confirm come first. Things seen out of scope. | |
| 16 | `convention` | Folder naming, files, what each type of report emphasizes, when status changes, that an implemented report is not rewritten. | |

Boxes: `<div class="box">`, `box ok`, `box warn`, `box bad`. Long tables in
`<div class="scroll"><table>`. Text from the model accepts `` `code` `` marks; prose in
`content.html` uses `<code>`. Write a literal double brace as `&#123;&#123;`. Escape `<` in code.

## Section 12: defaults

Project conventions and user preferences found in phase 1 rule. Without them, use:

- short docstring on every class (what it does, its parameters) and function; no comments
  in the code;
- the docstring at the top of each runnable file is its test guide: full command from the
  root, what it verifies, expected output, whether it costs anything;
- every operation has error treatment and each error is logged once, by a single policy
  instead of repeated blocks;
- logs configurable, with `info` shown or hidden, never mixed with the program's output;
- dependencies by constructor, concrete classes only in the assembly point;
- each class can be exercised alone with a small check at the end of its own file, without
  network, and one file exercises the whole flow. These must work the way the user really
  runs files (editor button, path, module).

Say the rules once here; show one complete short example only if a rule is not obvious.

## Writing

- Each decision carries its reason next to it. No reason, no decision.
- Concrete over abstract: numbers, names, commands, `file:line`.
- Short sentences, plain words, no marketing, no filler. Don't repeat in prose what a
  generated table already says; say what it means.
- Separate what was measured from what is assumed.
- Never state that something works if it was not run.

Build, look at the PNGs, open the page, and read it from the top once as someone who was
not in the conversation.
