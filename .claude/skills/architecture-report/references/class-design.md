# Phase 4 — Design the classes

The class diagram decides the code. Someone should be able to create every file from it,
with the right classes, signatures and wiring, before writing a single method body. Give
this phase most of your effort.

Contents: [1 Responsibilities](#1-from-flow-to-responsibilities) ·
[2 Shapes](#2-choose-the-shape) · [3 Relations](#3-relations) ·
[4 Methods](#4-methods-and-parameters) · [5 Wiring](#5-wiring-and-layers) ·
[6 Verify](#6-verify-the-design) · [7 Layout](#7-layout)

## 1. From flow to responsibilities

1. List the verbs of the flow (steps, decisions) and the nouns (data that travels).
2. For each verb ask the Single Responsibility question: **who would ask for this to
   change, and why?** The answer is an actor or a force: the business rule, the provider,
   the file format, the person running it, the configuration.
3. Group verbs that change for the same reason; separate verbs that change for different
   reasons, even when they run one after the other. Order in time is not a reason to live
   together.
4. Nouns that travel between steps and have rules of their own become data classes. Nouns
   that are just values stay parameters.
5. Write each group's responsibility in one sentence **without "and"**. If you can't, split
   it. If two groups produce the same sentence, join them.

A class per verb is the opposite mistake: to understand the flow one would open a dozen
files. One class per **reason to change**.

Before creating anything, look for what already exists in the project that does this job.
Existing classes enter the diagram with `existing: true`, with only the members the design
uses, and the reason for reusing them.

## 2. Choose the shape

Pick the simplest one that fits; moving down the list needs a reason.

| Shape | When |
|---|---|
| Plain parameter or built-in type | A value without rules |
| Function (`stereotype: "function"`) | One operation, no state, no dependencies worth injecting |
| Immutable data class | Values that travel together or must be valid as a set; validates itself when created |
| Enum | Closed list of alternatives |
| Class | State, dependencies, or several operations over the same thing |
| Interface (`Protocol`/`interface`/abstract) | There are two real implementations, **or** the dependency is slow, paid, external or non-deterministic and must be replaced in tests |
| Base class | Subtypes share behavior *and* are true specializations |

Class-only notation is used for functions too, so that the diagram shows the whole code:
a function is a box with one method.

**Inheritance** only when all hold: "B is an A" is true in every use; B keeps every promise
of A (accepts at least the same inputs, returns at most the same kinds, adds no new
surprises); what is shared is behavior, not just fields. Otherwise compose: receive the
object and call it. Never inherit to reuse a helper. Depth beyond one level needs a
strong reason.

**Interfaces** belong to who uses them, have only the methods that user calls, and use the
domain's words — no vendor types in the signature.

## 3. Relations

Every line has a kind and a reason.

| Kind | Meaning | What must be true in the members |
|---|---|---|
| `composes` | A owns B; B's life is inside A | A has an attribute of B's type |
| `aggregates` | A holds B, created elsewhere and possibly shared (the usual case for injected dependencies) | A has an attribute of B's type |
| `uses` | A receives or calls B only during a method | B in a parameter, return or call |
| `creates` | A instantiates B | some method of A builds it |
| `implements` | A fulfils interface B | same methods, same parameters |
| `inherits` | A specializes B | substitution holds |

Give multiplicity when it isn't one (`0..1`, `*`). For collections and shared objects say
who adds, who removes and whether it is mutable. A cycle between two classes means a
responsibility is on the wrong side: move the method, or introduce the data that both use.
Law of thumb: if A needs to walk through B to reach C, A probably wants a method on B.

## 4. Methods and parameters

For each class, in this order:

**Attributes** — what it must remember between calls, and nothing else. Private by default.
If a value only serves one method, it is a parameter. Type and reason for each.

**Constructor** — receives dependencies and fixed settings; leaves the object valid or
fails; does no work (no network, no files). More than five parameters means too many
responsibilities, not a need for a bigger constructor.

**Public methods** — what others ask of it, named from the caller's point of view, verb
first. Few. For each one:

- `params`: name, type, default if any, and **why it is needed and why it comes from
  here** (parameter vs attribute vs looked up). Prefer the specific value over the whole
  object when only one field is used. Avoid boolean flags that choose behavior: two
  methods or a strategy. An optional parameter needs a caller that omits it and another
  that passes it.
- `returns`: exact type. Distinguish absence (`X | None`) from failure (error). A command
  that changes state returns `None` or the id it created; a query changes nothing.
- `raises`: only types in `errors`.
- `does`: what happens, in one or two sentences, including the non-obvious algorithm or
  rule the implementer couldn't guess. How it works with the data matters: say what is
  read, transformed, checked and in which order when order matters.
- `why`: why the method exists and **why in this class** and not in the neighbor.
- `used_by`: real callers — `Class.method`, `flow:<node>`, or `external:<who>` for true
  entry points and framework callbacks only.

**Private methods** — include them when they carry a rule, a translation, a side effect or
a distinct failure. They are part of the skeleton: designs that list only public methods
make the implementer invent the rest. Skip purely mechanical one-liners.

Each "why" must be about *this* design: what would break, duplicate or become hard to
test if it weren't so. "For better organization", "separation of concerns" or "follows
SOLID" alone explain nothing.

For each class also: `responsibility`, `changes_when` (the one reason), `why` it exists,
and `isolated_test`: how to exercise it alone, with which fakes, and one expected result.
If that sentence is hard to write, the class is coupled — redesign.

## 5. Wiring and layers

- **One assembly point** creates concrete objects and hands them over. Everything else
  receives what it needs.
- **Layers** state which group may use which (`may_use`). Domain rules don't know
  frameworks, vendors, files, terminals or the web; edges know the domain, not the reverse.
  Two or three layers are usually enough; layers exist to forbid something — a layer that
  forbids nothing is decoration.
- Hidden dependencies — environment, clock, randomness, globals, working directory — are
  either passed in or confined to the edge.
- Where state is shared or concurrent, say who owns it and what protects it.

Apply SOLID as questions, not as ceremony: one reason to change (S); does the next case
enter as new code, along the axis that *really* varies (O); can every subtype replace its
base (L); does each client use all it depends on (I); who defines the interface, the rule
or the detail (D).

Patterns: read `patterns.md` now. Draw **sequences** for the main path and for the most
intricate failure or return; write messages as calls (`parse(text)`) so they are checked
against the methods.

## 6. Verify the design

1. Run `check` and fix the cause of each finding.
2. **Trace with data**: pick concrete input, go method by method, writing the real value
   passed and returned. Do it for the main path and each distinct failure.
3. **Change test**: take three plausible changes (from the requirements or the "Change"
   lens) and list which classes each would touch. One is good; more than two means a seam
   is in the wrong place. A change that needs *no* new code path today must not have
   produced any element today.
4. **Deletion test**: for each class, imagine it gone. If nothing gets worse, it goes.
5. **Naming test**: read only the diagram, aloud, as sentences ("Parser aggregates
   ExtractionEngine; asks it to extract a task from a message"). Where the sentence sounds
   odd, the name or the direction is wrong.
6. **Real API test**: for every call into a library or existing class, confirm in the
   installed source that it exists, with those parameters, and raises what you said.

Then freeze the first pass (`design-pass1.json`).

## 7. Layout

Boxes sit on a grid; lines are routed through the gutters. Place by meaning:

- rows by layer, entry points on top, infrastructure and data at the bottom;
- the central class in the middle column; its collaborators beside it;
- interface above its implementations, base above subtypes, same column when possible;
- classes linked by many lines adjacent to each other; leave an empty cell rather than
  force a line around a box.

Up to about 14 boxes per diagram stays readable. Omit lines to data classes that everyone
uses if they clutter — the types in the signatures already say it — but keep every line
that represents a call. `from_side`/`to_side` adjust a line. Look at the PNG and iterate.
