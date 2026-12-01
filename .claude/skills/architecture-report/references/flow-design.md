# Phase 2 — Draw the flow

The flow comes before the classes because it says **what happens**, in an order anyone
can follow, without deciding **who does it**. If you start with classes you invent
responsibilities; if you start with the flow you discover them. A reader who is not a
programmer should understand this drawing.

## Build it in this order

1. **Start**: the concrete trigger (a command, a request, a message, a schedule) and what
   arrives with it. One start per flow.
2. **Straight line**: the steps of the normal case, verb + object, one action each
   ("Validate the text", not "Processing"). Say nothing about classes yet.
3. **Branches**: after each step ask "can this go another way?". Each yes is a decision
   with a question for a text ("Valid output?") and one labeled exit per answer.
4. **Returns**: which branches come back to an earlier step? For each loop, what stops
   it? A loop without a limit is a defect in the design; draw the limit as a decision.
5. **Ends**: every place it can finish. Success may be one or several (`end`); each kind
   of failure is its own `fail` node, because the caller reacts differently to each.
6. **Data**: for each arrow, name what travels. If you can't say what a step receives and
   returns, the step isn't understood yet. Put it in the table under the diagram.

## Right size

- 6 to 14 nodes per diagram. Beyond that, split: a `main` overview plus one flow per
  complex step, referred to by name.
- A step that hides a decision ("validate and, if needed, fix") is two nodes.
- A step that nothing in the requirements or scenarios needs comes out.
- Don't draw implementation ("call `json.loads`"); draw meaning ("Read the file").

## Layout in the model

Nodes sit on a grid (`row`, `col`), lines are routed automatically.

- The main path goes straight down one column (`col` 1), one row per node.
- Failures and endings go to the right (`col` 2), on the row of the decision or the next.
- Alternative paths that come back go to the left (`col` 0) or further right.
- Returns upward leave and arrive by the side; set `from_side`/`to_side` (`left`,
  `right`, `top`, `bottom`) when the automatic choice is confusing.
- Give two branches of the same decision different columns or directions.
- A shared ending can have several arrows, but if they cross, duplicate the ending.
- Two returns to the same node read best from opposite sides. `check` warns about lines
  over boxes, lines over lines and labels on top of something; it does not warn about
  simple crossings, which you judge in the PNG.

## Analyze it before moving on

Read the finished drawing and write the analysis that goes under it in section 6:

- **Walk it** with three concrete inputs: ordinary, strange, broken. Where did you have
  to improvise?
- **Cost points**: which steps are slow, paid, irreversible or external? Everything that
  can be rejected cheaply must come before them. Reorder if it doesn't.
- **Commit points**: after which step is there something to undo if the rest fails? What
  if it stops right there and runs again (idempotency)?
- **State**: what has to survive between steps, between runs?
- **Concurrency**: can two of these run at once? Over the same data?
- **Seams**: groups of steps that change for the same reason. They are the candidates for
  classes in phase 4. Mark them now.

Phase 3 will add branches; come back and update the drawing.

## Link to the design

In phase 4, each `step` and `decision` gets `implemented_by` with the methods that perform
it. A step no method performs is a missing responsibility. A public method no step or
scenario reaches is probably unnecessary.
