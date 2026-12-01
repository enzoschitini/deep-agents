---
name: architecture-report
description: >-
  Designs the architecture of a solution and delivers it as an HTML report, without
  implementing code: the problem, the step-by-step flow with its branches, a detailed
  class diagram (entities, inheritance, relations, methods, parameters, each with its
  why), scenarios and edge cases, errors, design patterns used and rejected, and a
  second pass that trims whatever is not needed. Takes a description in the chat and/or
  a folder of context (code, ADRs, specs, technical docs) and follows the ADRs it is
  given. Use whenever the user wants to design, model, plan or rethink how a system,
  feature, refactoring or maintenance should be built before coding: "desenha a
  arquitetura", "monta o relatório de arquitetura", "quero um diagrama de classes",
  "como estruturar esse sistema", "refatora isso, mas primeiro o desenho", "analisa
  essa pasta e propõe a solução", "design doc", "class diagram", "software design" —
  even if they never say "report" or "skill". Not for implementing an approved design.
---

# architecture-report

You design; you do not implement. The product is one HTML report someone can read,
challenge and then use as the map for the code. The **class diagram is the heart**:
once it says which class owns which method, what the method receives and why, the
skeleton of the code is decided. Everything before it exists to get it right, and
everything after it exists to prove it is right.

Two failures are equally bad, and the whole process is built around avoiding both:

- **Too simple**: only the happy path works, responsibilities are mixed, and the next
  change becomes a refactoring.
- **Too robust**: classes, layers, options and patterns nobody uses yet.

The target in between: serves today's need fully, and tomorrow's change has an obvious
place to go without rewriting what works.

## Boundaries

- **Write only inside the report folder** (and the scratch directory). Never edit, move
  or create source code, config, ADRs or other docs. If asked to implement in the same
  breath, deliver the report first and stop there for approval.
- **Probing is allowed, changing is not.** Read code, read installed libraries, run
  read-only commands, and run throwaway probes from the scratch directory to see how
  something really behaves. Nothing that costs money, touches the network beyond reading
  docs, or has side effects.
- **Do not write ADRs.** They are an input. If the design makes a decision that deserves
  one, say so in the "to check" section.
- **Do not interrogate the user.** When the request says what is wanted, decide the how,
  and put each decision you made on their behalf in section 15 so they can change it.
  Ask only when two readings of the request would lead to different systems and nothing
  in the material decides between them — then ask once, before designing.

## Language

Write the report in the language the user writes in (code identifiers in English unless
the project says otherwise). Set `meta.language` (`pt-BR`, `it`, `en`...); labels exist
for pt, it and en, and other languages can override them with a `labels` object in
`design.json`.

## Where the report goes

```
<project or package>/docs/<YYYY-MM-DD>-<type>-<subject>/
├── index.html               the report (generated, never edited by hand)
└── source/
    ├── design.json          the model: flow, classes, scenarios, decisions
    ├── design-pass1.json    the first pass, frozen before leaning
    └── content.html         the prose of the 16 sections
type: new | feature | refactoring | maintenance (translated in the folder name)
```

Follow the project's own convention if it has one, and the location the user names over
everything. `<project or package>` is the smallest folder that contains what is being
designed. The design lives in a model rather than in hand-drawn SVG because diagrams,
class documentation and coverage tables all come from the same data: they cannot
contradict each other, and the scripts can check what a reader would miss.

## Process

Work through the phases in order. Create a todo per phase. Read each reference when you
reach its phase, not before.

### 1. Understand — `references/intake.md`
Inventory everything the user gave (chat, folder, ADRs, specs, docs, code), read it, and
extract requirements, binding decisions, constraints and the real problem behind the
request. Reproduce current failures when there is existing code. Output: `sources`,
`requirements`, `constraints` in `design.json`, and a problem statement you could defend.

### 2. Draw the flow — `references/flow-design.md`
Before any class: where it starts, what happens step by step, where it branches, where
it comes back, and every place it can end. Output: `flows`.

### 3. Predict — `references/scenarios.md`
Walk the flow asking what else can happen at each step. Alternative paths, edge cases,
failures, and how people will really operate it. Output: `scenarios`, `errors`, and a
flow updated with the branches you found.

### 4. Design the classes — `references/class-design.md`
The heart. Turn flow steps into responsibilities, responsibilities into classes, and
define every attribute, method and parameter with its reason. Choose patterns by signal
with `references/patterns.md`. Output: `layers`, `classes`, `relations`, `patterns`,
`sequences`.

This first design must already contain nothing unnecessary: every element is used by a
flow step, a scenario or another element. Run `check` until there are no errors, then
freeze it: copy `design.json` to `design-pass1.json`.

### 5. Lean it — `references/leaning.md`
Judge your own work as a skeptical reviewer. Question every element, especially what
`lean` lists, and remove or merge what does not earn its place — **without losing any
requirement or scenario**. Output: `leaning`, and each remaining class with its
`keep_because`.

### 6. Write and build — `references/report-sections.md`
Write the prose of the 16 sections in `content.html`, build, **look at the diagrams**,
and read the report as the person who will implement it.

## Tools

Standard-library Python, no installation. `<skill>` is this skill's folder.

```bash
python <skill>/scripts/report.py check <report>/source    # errors and warnings
python <skill>/scripts/report.py lean  <report>/source    # what to question in phase 5
python <skill>/scripts/report.py build <report>/source    # check + index.html
python <skill>/scripts/report.py shots <report>/source <scratch>/shots   # PNGs to look at
```

The format of `design.json` is in `references/model-schema.md`; read it when you write
the first part of the model. `check` works on a partial model, so run it as you go and
read only the findings about what you already wrote.

`check` verifies what is mechanical: references exist, the flow has no dead ends, every
method has a user, calls have a line in the diagram, implementations match their
interface, dependency rules hold, ADRs are covered, nothing was lost between passes. It
cannot tell whether a reason is true or a class is well chosen. Never satisfy it by
inventing a user, a reason or an external caller: an element that fails the check is
usually telling you it should not exist.

## Before delivering

Do these; each one has caught a real defect.

1. **Trace the flow through the classes.** For each main and failure scenario, follow the
   methods one by one with concrete data. At each call: does the caller have the object?
   the arguments? what comes back? Where you need something that is not in the diagram
   (a private helper, a field, a conversion), the diagram is incomplete — add it.
2. **Look at every PNG from `shots`.** Fix crossings, overlaps and unreadable labels by
   moving `row`/`col` or setting `from_side`/`to_side`. A diagram nobody can follow does
   not decide the code.
3. **Check the claims.** Anything about how a library, framework or existing code behaves
   is measured, documented or read — otherwise it says "assumed" in the report.
4. **Reread as the implementer.** Could they write every file without asking you? Reread
   as the person who runs it: how is each file executed, from which folder, with which
   button?
5. **Compare with the request, sentence by sentence.** Every thing the user asked for is
   in a requirement, or in "to check" with the reason it is not.

## Delivering

Tell the user, briefly and in their language: where the report is, the most important
thing found about the problem, the shape of the solution in a few lines, what the second
pass removed or merged, ADR conflicts if any, and the decisions they should check. Say
plainly what was measured and what was assumed. Do not paste the report in the chat, do
not implement, do not commit.

When they ask for changes, edit the model and the prose, rebuild, and look again. Once a
design was implemented, do not rewrite it: the next change gets its own folder.
