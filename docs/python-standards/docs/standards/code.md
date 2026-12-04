# Code

Quotes, spacing, imports and line breaks belong to the formatter. What is here is what requires judgment.

## Names
- **NAM-1** Names state the business intent: `pending_orders`, instead of `data` or `list2`.
- **NAM-2** Functions start with a verb; booleans with `is_`, `has_` or `can_`.
- **NAM-3** One concept has a single name across the whole project.
- **NAM-4** A single language for names: <Portuguese or English>.

## Functions and modules
- **FUN-1** A function does one thing. If its name needs an "and", split it.
- **FUN-2** With more than 4 parameters, group them in an object or use named arguments.
- **FUN-3** Handle invalid cases first and return early.
- **FUN-4** Values with business meaning become named constants or an `Enum`.
- **FUN-5** Importing a module does no work: no connection, network or file read.
- **FUN-6** A rule repeated in three places becomes a function.

## Types and contracts
- **TYP-1** Functions have type hints on parameters and return.
- **TYP-2** Structured data uses `dataclass`, `TypedDict` or a validated model, instead of a loose `dict`.
- **TYP-3** `Any` and `# type: ignore` come with the reason in a comment.
- **TYP-4** An optional return is declared (`Order | None`) and handled by the caller.

## Comments and cleanup
- **CMT-1** Comments explain the reason; the code shows what is done.
- **CMT-2** Modules and public functions with non-obvious behavior have a docstring.
- **CMT-3** Dead and commented-out code is removed; Git keeps the history.
- **CMT-4** A `TODO` cites the corresponding task or issue.
- **CMT-5** `# noqa` names the specific rule and the reason.
