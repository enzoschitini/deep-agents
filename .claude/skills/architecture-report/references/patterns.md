# Design patterns — choose by signal, not by catalog

A pattern is a price paid today (indirection, names, files) to make a specific change
cheap. An abstraction created before the second change is usually the wrong one. So:

1. Look for **signals** in the flow, the scenarios and the existing code.
2. Each signal is a hypothesis. Put it through the **first question**; if it stops there,
   the pattern is out.
3. Check **when not**.
4. Ask the decisive one: **what exactly gets worse without it, in this design, today?**
   The answer goes in `without`. If it starts with "in the future" or "if one day", the
   pattern goes to *discarded* with the trigger that would bring it back in `revisit`.
5. Prefer the language's own form: a function passed as argument, a dictionary, a
   `Protocol`, a decorator, a generator, a context manager, a frozen data class.

Record the ones considered and rejected too. They are half of the value of section 13:
they show the reader which temptations were examined and what would change the answer.

If the project offers a pattern knowledge base or skill (for instance `python-pattern`
references), consult the page of each pattern you are about to use or reject.

| Pattern | Signal | First question | When not |
|---|---|---|---|
| **Strategy** | an `if`/enum picks the algorithm; the choice comes from outside | Is there really more than one way? | one way; a function argument is enough; variants differ only by a number |
| **Adapter** | foreign names, types or exceptions inside rules; two vendors for one job | Does something that does the job already exist, with another interface? | one vendor called in one place; the target interface would equal the SDK |
| **Facade** | several callers repeat the same sequence over several pieces | Does the caller need to combine several pieces? | one piece; each caller needs different control |
| **Decorator** | the same before/after around many operations; optional extras that combine | Is the extra independent of what it wraps? | always needed and the class is yours; single place |
| **Factory function / Method** | creation depends on data; fluxes equal except for the object created | Does the created type vary? | always the same class; a dictionary resolves |
| **Abstract Factory** | several objects chosen by the same criterion that must match | More than one kind of object per criterion? | one family; mixing does no harm |
| **Builder** | object assembled in stages, valid only when complete | Is it assembled in stages? | named arguments suffice |
| **Template Method** | nearly equal processes, same order, few steps differ | Is there more than one variant? | pass the step as a function |
| **State** | the same question about the phase in several methods | Does behavior change along its life? | two phases; phases only allow or forbid (use a transition table) |
| **Observer** | one fact, several independent reactions, list grows | Do several parts react? | one reaction; the reaction is part of the operation; an answer is needed |
| **Command** | actions stored, undone, queued, repeated | Is something done with the request besides running it? | call the method |
| **Chain of Responsibility** | candidates tried in order; first that can, handles | Can more than one handle it? | fixed small list in one place |
| **Composite** | tree of unknown depth treated uniformly | Does an item contain items of the same kind? | fixed two levels |
| **Iterator** | traversal rewritten by callers; large or paged source | Is it not already an iterable? | a list is fine; use a generator |
| **Repository** | storage queries inside rules | Is there persistence with rules around it? | one query in one place |
| **Proxy** | control if, when or where the real object is reached | Is it about access rather than extra behavior? | log or cache: decorator |
| **Mediator** | several objects hold references to each other | More than two affecting each other? | two objects |
| **Memento** | go back to a previous internal state | Will someone really go back? | immutable value: keep the reference |
| **Singleton** | two instances would be an error | Does a second instance break something? | create once in the assembly point and pass it |
| **Bridge** | two independent dimensions multiply subclasses | Do two things vary? | one varies |
| **Flyweight** | memory measured as a problem by equal objects | Was it measured? | not measured |
| **Prototype** | copying without knowing the class | A copy, or a new object? | `replace()` |
| **Visitor** | many operations over a stable set of types | Different types, several operations? | one operation |
| **Interpreter** | rules come from outside and combine | Do rules change faster than deploys? | a list of functions |
| **Dependency injection** (principle) | rule builds or imports something slow, paid, external | Does it change, cost or hinder tests? | stable, fast, deterministic |

Architectural shapes (layers, ports and adapters, pipeline, event-driven, queue, CQRS,
plugin) follow the same rule: name the signal, name what gets worse without it. "Pipeline
of pluggable steps" for a fixed sequence of four calls is the typical excess; a method
that calls four things in order is already the design.

Signs of a misplaced pattern to check on your own design: interface with one
implementation that is fast and deterministic; a class that only forwards; a registry with
one entry; configuration for what never varies; a base class with one child; a pattern
name in a class name with no domain meaning (`AbstractProcessorFactory`).
