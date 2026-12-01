# `design.json`

One JSON object. Fields marked * are required. "Reason" means a real justification (the
checker rejects a word or two). Prose fields are in the report language and accept
`` `code` `` marks.

**References** (`covered_by`, `elements`, `implemented_by`, `handled_by`, `used_by`,
`where`) are lists of: `"Class"`, `"Class.method"`, `"flow:<node id>"`, or
`"external:<who>"` (people, frameworks, schedulers — not an escape for missing callers).

```jsonc
{
  "meta": {                       // all *
    "title": "", "language": "pt-BR", "type": "new|feature|refactoring|maintenance",
    "subject": "short-slug", "date": "YYYY-MM-DD", "status": "waiting for approval", "scope": "path or boundary"
  },
  "sources":      [{"id": "adr-1", "kind": "adr|spec|doc|code|data|chat|convention", "path": "", "used_for": ""}],
  "requirements": [{"id": "R1", "text": "", "source": "<source id>", "covered_by": []}],
  "constraints":  [{"id": "ADR-001", "source": "<source id>", "statement": "the decision",
                    "status": "accepted|proposed|superseded|deprecated|rejected",
                    "how": "reason: how the design follows it (or why it is not binding)", "elements": [],
                    "not_applicable": "reason, instead of how/elements", "conflict": "optional"}],
  "scenarios":    [{"id": "S1", "kind": "main|alternative|edge|failure|operational", "situation": "", "expected": "",
                    "handled_by": [], "error": "optional error name", "evidence": "measured|documented|read|assumed"}],

  "flows": [{
    "id": "main", "title": "", "caption": "optional",
    "nodes": [{"id": "validate", "kind": "start|step|decision|end|fail", "text": "", "row": 0, "col": 1,
               "implemented_by": ["Parser.parse"]}],        // steps and decisions *
    "edges": [{"from": "", "to": "", "label": "* on decision exits", "from_side": "", "to_side": ""}]
  }],                              // node ids unique across flows

  "layers": [{"name": "core", "may_use": ["..."], "why": ""}],   // optional; then every class needs "layer"

  "classes": [{
    "name": "Parser", "generic": "[T]", "stereotype": "dataclass frozen|Protocol|enum|function|...",
    "file": "parser.py", "layer": "core", "row": 1, "col": 1,
    "existing": false,             // true: only "why" and the members used are needed
    "responsibility": "reason", "changes_when": "reason", "why": "reason", "keep_because": "reason",
    "isolated_test": "how to exercise it alone",
    "attributes": [{"name": "engine", "type": "Engine", "visibility": "-", "default": null, "why": "reason"}],
    "methods": [{
      "name": "parse", "visibility": "+",
      "params": [{"name": "text", "type": "str", "default": null, "why": "reason"}],
      "returns": "T",              // use "None"; constructors (__init__) may omit it
      "returns_why": "optional", "raises": ["ErrorName"],
      "does": "", "why": "reason: why it exists and why here", "used_by": ["ParserCli.run"]
    }]
  }],
  "relations": [{"from": "Parser", "to": "Engine", "kind": "inherits|implements|composes|aggregates|uses|creates",
                 "label": "", "multiplicity": "", "why": "reason", "from_side": "", "to_side": ""}],

  "errors":    [{"name": "ParserError", "parent": "Exception", "when": "", "action": "what the caller does"}],
  "sequences": [{"id": "success", "title": "", "caption": "",
                 "participants": ["Parser", "Engine"],
                 "messages": [{"from": "Parser", "to": "Engine", "text": "extract(task)", "kind": "call|return"}],
                 "fragments": [{"label": "up to 3x", "start": 2, "end": 3}]}],   // message numbers, from 1
  "patterns": {
    "used":      [{"name": "Strategy", "where": ["Engine"], "signal": "reason", "without": "reason: what gets worse today"}],
    "discarded": [{"name": "", "why": "reason", "revisit": "trigger"}]
  },
  "leaning": [{"element": "Class or Class.method", "action": "removed|merged|kept", "into": "when merged", "reason": "reason"}],
  "labels": {}                     // optional overrides of assets/labels.json
}
```

Notes:

- `default` is written as it appears in the code, as text: `"None"`, `"3"`, `"\"WARNING\""`.
- A self-call in a sequence has the same `from` and `to`. Messages to a class of the model
  are checked against its methods; outside participants (a person, the model, a database)
  are free text.
- `keep_because` is filled in phase 5; until then `check` lists it as missing for each
  class. That is the only acceptable error when freezing the first pass.
- `leaning` elements that are not classes or methods (a parameter, a setting, an error) are
  fine when `removed` or `merged`.
- A function is a class entry with `"stereotype": "function"` and one method of the same
  name, referred to as `build_parser.build_parser`.
- Use a data class in attributes freely; lines to data classes are optional.
