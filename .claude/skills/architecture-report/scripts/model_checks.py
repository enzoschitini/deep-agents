"""Checks that a design model is complete and agrees with itself.

How to test, from this folder (standard library only, no cost):
    python model_checks.py

Checks: a good model passes and each deliberate defect is reported.
Expected last line: "model_checks: ok".
"""

import copy
import re

SECTIONS = (
    "summary",
    "problem",
    "objectives",
    "approaches",
    "architecture",
    "flow",
    "class-diagram",
    "classes",
    "interactions",
    "errors",
    "usage",
    "standards",
    "patterns",
    "plan",
    "to-check",
    "convention",
)
TYPES = ("new", "feature", "refactoring", "maintenance")
RELATIONS = ("inherits", "implements", "composes", "aggregates", "uses", "creates")
SCENARIOS = ("main", "alternative", "edge", "failure", "operational")
EVIDENCE = ("measured", "documented", "read", "assumed")
NODES = ("start", "step", "decision", "end", "fail")
DATA = ("dataclass", "enum", "schema", "value", "record", "exception", "typeddict", "pydantic")
INTERFACES = ("protocol", "interface", "abstract", "abc")
MIN_REASON = 15


class Report:
    """Collects the findings of a check.

    Parameters:
        errors: findings that block the report.
        warnings: findings the designer must look at.
    """

    def __init__(self):
        """Starts empty."""
        self.errors = []
        self.warnings = []

    def need(self, condition, message):
        """Records message as an error unless condition holds."""
        if not condition:
            self.errors.append(message)
        return bool(condition)

    def hint(self, condition, message):
        """Records message as a warning unless condition holds."""
        if not condition:
            self.warnings.append(message)


def _reason(item, key):
    """Tells whether a justification is present and is more than a word or two."""
    return len(str(item.get(key) or "").strip()) >= MIN_REASON


def _has(item, *words):
    """Tells whether the stereotype of a class mentions one of the words."""
    stereotype = (item.get("stereotype") or "").lower()
    return any(word in stereotype for word in words)


def _mentions(text, name):
    """Tells whether a type expression mentions a class name."""
    return re.search(rf"\b{re.escape(name)}\b", text or "") is not None


class ModelChecker:
    """Runs every check over one design model.

    Parameters:
        model: the parsed design.json.
        content: the text of content.html, if available.
        baseline: the parsed first-pass model, if available.
    """

    def __init__(self, model, content=None, baseline=None):
        """Indexes classes, methods, relations and flow nodes."""
        self.model = model
        self.content = content
        self.baseline = baseline
        self.report = Report()
        self.classes = {c.get("name", "?"): c for c in model.get("classes", [])}
        self.methods = {
            f"{name}.{m.get('name', '?')}": m for name, c in self.classes.items() for m in c.get("methods", [])
        }
        self.relations = model.get("relations", [])
        self.nodes = {n.get("id", "?"): n for f in model.get("flows", []) for n in f.get("nodes", [])}
        self.errors = {e.get("name", "?"): e for e in model.get("errors", [])}

    def run(self):
        """Runs all checks and returns the report."""
        self._meta()
        self._inputs()
        self._flows()
        self._class_list()
        self._relation_list()
        self._calls()
        self._layers()
        self._scenarios()
        self._sequences()
        self._error_list()
        self._patterns()
        self._leaning()
        self._content()
        return self.report

    def _known(self, ref):
        """Tells whether a reference points to something in the model."""
        if ref.startswith("external:"):
            return len(ref) > len("external:") + 2
        if ref.startswith("flow:"):
            return ref[5:] in self.nodes
        return ref in self.classes or ref in self.methods

    def _refs(self, owner, refs, what, required=True):
        """Checks a list of references."""
        if required:
            self.report.need(refs, f"{owner}: {what} is empty")
        for ref in refs or []:
            self.report.need(self._known(ref), f"{owner}: {what} points to unknown element '{ref}'")

    def _meta(self):
        """Checks the identification of the report."""
        meta = self.model.get("meta", {})
        for key in ("title", "language", "type", "subject", "date", "status", "scope"):
            self.report.need(meta.get(key), f"meta.{key} is missing")
        self.report.need(meta.get("type") in TYPES, f"meta.type must be one of {', '.join(TYPES)}")
        self.report.need(
            re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(meta.get("date", ""))), "meta.date must be YYYY-MM-DD"
        )

    def _inputs(self):
        """Checks sources, binding decisions and requirements."""
        need = self.report.need
        sources = {s.get("id") for s in self.model.get("sources", [])}
        need(sources, "sources is empty: list what the design was based on, even if only the chat")
        for source in self.model.get("sources", []):
            need(source.get("kind") and source.get("used_for"), f"source {source.get('id')}: kind and used_for are required")
        for item in self.model.get("constraints", []):
            name = f"constraint {item.get('id')}"
            need(item.get("source") in sources, f"{name}: source must be one of the sources ids")
            need(item.get("statement"), f"{name}: statement is missing")
            if item.get("status") != "accepted":
                need(_reason(item, "how"), f"{name}: status is '{item.get('status')}', say in 'how' how it was treated")
                continue
            if item.get("not_applicable"):
                need(_reason(item, "not_applicable"), f"{name}: explain why it does not apply")
                continue
            need(_reason(item, "how"), f"{name}: 'how' must say how the design follows it")
            self._refs(name, item.get("elements"), "elements")
        need(self.model.get("requirements"), "requirements is empty")
        for item in self.model.get("requirements", []):
            name = f"requirement {item.get('id')}"
            need(item.get("text"), f"{name}: text is missing")
            need(item.get("source") in sources, f"{name}: source must be one of the sources ids")
            self._refs(name, item.get("covered_by"), "covered_by")

    def _flows(self):
        """Checks that each flow has one start, no dead ends and no unreachable nodes."""
        need = self.report.need
        flows = self.model.get("flows", [])
        need(flows, "flows is empty: draw the step by step flow before the classes")
        total = sum(len(f.get("nodes", [])) for f in flows)
        need(total == len(self.nodes), "flow node ids must be unique across all flows")
        for flow in flows:
            nodes = {n.get("id"): n for n in flow.get("nodes", [])}
            edges = flow.get("edges", [])
            name = f"flow {flow.get('id')}"
            need(flow.get("id") and flow.get("title"), f"{name}: id and title are required")
            following = {}
            for edge in edges:
                if need(edge.get("from") in nodes and edge.get("to") in nodes, f"{name}: edge {edge} refers to unknown node"):
                    following.setdefault(edge["from"], []).append(edge)
            starts = [i for i, n in nodes.items() if n.get("kind") == "start"]
            need(len(starts) == 1, f"{name}: needs exactly one start node")
            need(any(n.get("kind") == "end" for n in nodes.values()), f"{name}: needs at least one end node")
            for node_id, node in nodes.items():
                self._flow_node(name, node_id, node, following.get(node_id, []))
            reached, queue = set(starts), list(starts)
            while queue:
                for edge in following.get(queue.pop(), []):
                    if edge["to"] not in reached:
                        reached.add(edge["to"])
                        queue.append(edge["to"])
            for node_id in nodes.keys() - reached:
                need(False, f"{name}: node {node_id} cannot be reached from the start")
            finishing = {i for i, n in nodes.items() if n.get("kind") in ("end", "fail")}
            changed = True
            while changed:
                previous = len(finishing)
                finishing |= {i for i, out in following.items() if any(e["to"] in finishing for e in out)}
                changed = len(finishing) != previous
            for node_id in nodes.keys() - finishing:
                need(False, f"{name}: node {node_id} never reaches an end")

    def _flow_node(self, name, node_id, node, out):
        """Checks one node of a flow."""
        need = self.report.need
        where = f"{name}, node {node_id}"
        kind = node.get("kind")
        need(kind in NODES, f"{where}: kind must be one of {', '.join(NODES)}")
        need(node.get("text"), f"{where}: text is missing")
        need("row" in node and "col" in node, f"{where}: row and col are required")
        if kind == "decision":
            need(len(out) >= 2, f"{where}: a decision needs at least two exits")
            need(all(e.get("label") for e in out), f"{where}: every exit of a decision needs a label")
        if kind in ("end", "fail"):
            need(not out, f"{where}: an end node cannot have exits")
        elif kind in ("start", "step"):
            need(len(out) == 1, f"{where}: needs exactly one exit; use a decision to branch")
        if kind in ("step", "decision") and self.classes:
            self._refs(where, node.get("implemented_by"), "implemented_by")

    def _class_list(self):
        """Checks every class, attribute, method and parameter."""
        need = self.report.need
        if self.model.get("meta", {}).get("type") != "maintenance":
            need(self.classes, "classes is empty")
        need(len(self.classes) == len(self.model.get("classes", [])), "class names must be unique")
        for name, item in self.classes.items():
            need("row" in item and "col" in item, f"class {name}: row and col are required")
            need(item.get("file"), f"class {name}: file is missing")
            names = [m.get("name") for m in item.get("methods", [])]
            need(len(names) == len(set(names)), f"class {name}: repeated method names")
            if item.get("existing"):
                need(_reason(item, "why"), f"class {name}: say in 'why' why the existing class is reused")
                continue
            for key in ("responsibility", "changes_when", "why", "keep_because"):
                need(_reason(item, key), f"class {name}: '{key}' needs a real justification")
            need(item.get("methods") or item.get("attributes"), f"class {name}: has no attributes and no methods")
            for attribute in item.get("attributes", []):
                where = f"{name}.{attribute.get('name')}"
                need(attribute.get("type"), f"attribute {where}: type is missing")
                need(_reason(attribute, "why"), f"attribute {where}: 'why' needs a real justification")
            for method in item.get("methods", []):
                self._method(f"{name}.{method.get('name')}", item, method)
            self._smells(name, item)

    def _method(self, where, owner, method):
        """Checks one method."""
        need = self.report.need
        need(method.get("does"), f"method {where}: 'does' is missing")
        need(_reason(method, "why"), f"method {where}: 'why' needs a real justification")
        if not method.get("name", "").startswith("__"):
            need(method.get("returns"), f"method {where}: returns is missing (use None)")
        for param in method.get("params", []):
            need(param.get("type"), f"parameter {where}({param.get('name')}): type is missing")
            need(_reason(param, "why"), f"parameter {where}({param.get('name')}): 'why' needs a real justification")
        self._refs(f"method {where}", method.get("used_by"), "used_by")
        need(where not in (method.get("used_by") or []), f"method {where}: cannot justify itself by using itself")
        if method.get("visibility") == "-":
            outside = [r for r in method.get("used_by") or [] if r.split(".")[0] != owner["name"] and not r.startswith("flow:")]
            need(not outside, f"method {where}: private but used by {', '.join(outside)}")
        for error in method.get("raises", []):
            need(error in self.errors, f"method {where}: raises '{error}', which is not in errors")

    def _smells(self, name, item):
        """Records hints of classes doing too much or too little."""
        hint = self.report.hint
        methods = item.get("methods", [])
        public = [m for m in methods if m.get("visibility", "+") == "+" and not m["name"].startswith("__")]
        hint(len(public) <= 7, f"class {name}: {len(public)} public methods, check for more than one responsibility")
        for method in methods:
            limit = 5 if method["name"] == "__init__" else 4
            hint(len(method.get("params", [])) <= limit, f"method {name}.{method['name']}: too many parameters")
        for word in ("Manager", "Helper", "Utils", "Util", "Processor", "And"):
            hint(not re.search(rf"{word}(?![a-z])", name), f"class {name}: '{word}' in the name hides the responsibility")

    def _related(self, source, target):
        """Tells whether source may call target, directly or through a supertype."""
        targets = {target}
        for relation in self.relations:
            if relation.get("from") == target and relation.get("kind") in ("inherits", "implements"):
                targets.add(relation.get("to"))
        return any(r.get("from") == source and r.get("to") in targets for r in self.relations)

    def _relation_list(self):
        """Checks the lines of the class diagram against the members."""
        need = self.report.need
        touched = set()
        parents = {}
        for relation in self.relations:
            source, target, kind = relation.get("from"), relation.get("to"), relation.get("kind")
            name = f"relation {source} -> {target}"
            if not need(source in self.classes and target in self.classes, f"{name}: unknown class"):
                continue
            touched |= {source, target}
            need(kind in RELATIONS, f"{name}: kind must be one of {', '.join(RELATIONS)}")
            need(_reason(relation, "why"), f"{name}: 'why' needs a real justification")
            if kind in ("composes", "aggregates") and not self.classes[source].get("existing"):
                types = [a.get("type", "") for a in self.classes[source].get("attributes", [])]
                need(any(_mentions(t, target) for t in types), f"{name}: {kind}, but {source} has no attribute of type {target}")
            if kind in ("inherits", "implements"):
                parents.setdefault(source, []).append(target)
                self._contract(name, source, target)
        if len(self.classes) > 1:
            for name in self.classes.keys() - touched:
                need(False, f"class {name}: not connected to any other class")
        for name in parents:
            seen, queue = set(), list(parents[name])
            while queue:
                current = queue.pop()
                if not need(current != name, f"class {name}: inherits from itself"):
                    break
                if current not in seen:
                    seen.add(current)
                    queue += parents.get(current, [])
        for name, item in self.classes.items():
            if item.get("existing"):
                continue
            for other in self.classes:
                if other == name:
                    continue
                held = any(_mentions(a.get("type"), other) for a in item.get("attributes", []))
                if held and not _has(self.classes[other], *DATA):
                    need(self._related(name, other), f"class {name}: holds a {other} but the diagram has no line between them")

    def _contract(self, name, source, target):
        """Checks that a subtype offers the methods of its interface with the same parameters."""
        if not _has(self.classes[target], *INTERFACES) or self.classes[source].get("existing"):
            return
        own = {m["name"]: m for m in self.classes[source].get("methods", [])}
        for method in self.classes[target].get("methods", []):
            if not self.report.need(method["name"] in own, f"{name}: {source} lacks {method['name']}() of the interface"):
                continue
            expected = [p.get("name") for p in method.get("params", [])]
            actual = [p.get("name") for p in own[method["name"]].get("params", [])]
            self.report.need(expected == actual, f"{name}: {method['name']}() has different parameters in {source}")

    def _calls(self):
        """Checks that every call between classes has a line in the diagram."""
        for where, method in self.methods.items():
            owner = where.split(".")[0]
            for ref in method.get("used_by") or []:
                caller = ref.split(".")[0]
                if caller in self.classes and caller != owner:
                    self.report.need(
                        self._related(caller, owner),
                        f"method {where}: used by {ref}, but the diagram has no line {caller} -> {owner}",
                    )

    def _layers(self):
        """Checks that lines respect the dependency rule and have no cycles."""
        layers = {layer.get("name"): layer.get("may_use", []) for layer in self.model.get("layers", [])}
        graph = {}
        for relation in self.relations:
            source, target = relation.get("from"), relation.get("to")
            if source not in self.classes or target not in self.classes:
                continue
            if source != target:
                graph.setdefault(source, set()).add(target)
            a, b = self.classes[source].get("layer"), self.classes[target].get("layer")
            if layers and a and b and a != b:
                self.report.need(b in layers.get(a, []), f"relation {source} -> {target}: layer '{a}' may not use '{b}'")
        for name, item in self.classes.items():
            if layers:
                self.report.need(item.get("layer") in layers, f"class {name}: layer must be one of {', '.join(layers)}")
        for start in graph:
            seen, queue = set(), list(graph[start])
            while queue:
                current = queue.pop()
                if current == start:
                    self.report.hint(False, f"class {start}: is part of a dependency cycle")
                    break
                if current not in seen:
                    seen.add(current)
                    queue += graph.get(current, ())

    def _scenarios(self):
        """Checks the scenarios and their coverage."""
        need = self.report.need
        items = self.model.get("scenarios", [])
        kinds = {s.get("kind") for s in items}
        for kind in SCENARIOS:
            need(kind in kinds, f"scenarios: no '{kind}' scenario was considered")
        ids = [s.get("id") for s in items]
        need(len(ids) == len(set(ids)), "scenario ids must be unique")
        for item in items:
            name = f"scenario {item.get('id')}"
            need(item.get("kind") in SCENARIOS, f"{name}: kind must be one of {', '.join(SCENARIOS)}")
            need(item.get("situation") and item.get("expected"), f"{name}: situation and expected are required")
            need(item.get("evidence") in EVIDENCE, f"{name}: evidence must be one of {', '.join(EVIDENCE)}")
            self._refs(name, item.get("handled_by"), "handled_by")
            if item.get("error"):
                need(item["error"] in self.errors, f"{name}: error '{item['error']}' is not in errors")

    def _sequences(self):
        """Checks that sequence messages call methods that exist."""
        for sequence in self.model.get("sequences", []):
            name = f"sequence {sequence.get('id')}"
            participants = sequence.get("participants", [])
            for message in sequence.get("messages", []):
                for end in (message.get("from"), message.get("to")):
                    self.report.need(end in participants, f"{name}: unknown participant {end}")
                if message.get("kind") == "return" or message.get("to") not in self.classes:
                    continue
                target = self.classes[message["to"]]
                called = re.match(r"\s*([\w.]+)\s*\(", message.get("text", ""))
                if self.report.need(called, f"{name}: '{message.get('text')}' should be written as method(...)"):
                    found = f"{message['to']}.{called.group(1)}" in self.methods
                    self.report.need(
                        found or called.group(1) == message["to"] or target.get("existing"),
                        f"{name}: {message['to']} has no method {called.group(1)}()",
                    )

    def _error_list(self):
        """Checks that each error is raised somewhere and has an action."""
        raised = {e for m in self.methods.values() for e in m.get("raises", [])}
        raised |= {s.get("error") for s in self.model.get("scenarios", [])}
        parents = {e.get("parent") for e in self.errors.values()}
        for name, item in self.errors.items():
            self.report.need(name in raised or name in parents, f"error {name}: nothing raises it")
            self.report.need(
                item.get("when") and item.get("action"), f"error {name}: 'when' and 'action' (what the caller does) are required"
            )

    def _patterns(self):
        """Checks the pattern decisions."""
        patterns = self.model.get("patterns", {})
        for item in patterns.get("used", []):
            name = f"pattern {item.get('name')}"
            self._refs(name, item.get("where"), "where")
            for key in ("signal", "without"):
                self.report.need(_reason(item, key), f"{name}: '{key}' needs a real justification")
        for item in patterns.get("discarded", []):
            name = f"discarded pattern {item.get('name')}"
            self.report.need(_reason(item, "why"), f"{name}: 'why' needs a real justification")
            self.report.need(item.get("revisit"), f"{name}: 'revisit' (what would change the decision) is missing")
        if self.classes:
            self.report.need(patterns.get("discarded"), "patterns.discarded is empty: say what was considered and rejected")

    def _leaning(self):
        """Checks the second pass against the first."""
        need = self.report.need
        explained = {}
        for item in self.model.get("leaning", []):
            name = f"leaning {item.get('element')}"
            explained[item.get("element")] = item
            need(item.get("action") in ("removed", "merged", "kept"), f"{name}: action must be removed, merged or kept")
            need(_reason(item, "reason"), f"{name}: 'reason' needs a real justification")
            if item.get("action") == "merged":
                need(self._known(item.get("into") or ""), f"{name}: 'into' must be an element of the final design")
            exists = self._known(item.get("element") or "")
            if item.get("action") == "kept":
                need(exists, f"{name}: marked as kept but is not in the design")
            elif item.get("action"):
                need(not exists, f"{name}: marked as {item['action']} but is still in the design")
        if self.baseline is None:
            return
        for key in ("requirements", "scenarios", "constraints"):
            after = {i.get("id") for i in self.model.get(key, [])}
            for item in self.baseline.get(key, []):
                need(item.get("id") in after, f"second pass lost {key[:-1]} {item.get('id')}")
        for item in self.baseline.get("classes", []):
            gone = item["name"] not in self.classes
            if gone:
                need(explained.get(item["name"], {}).get("action") in ("removed", "merged"), f"class {item['name']} left the design without an entry in leaning")
                continue
            for method in item.get("methods", []):
                full = f"{item['name']}.{method['name']}"
                if full not in self.methods:
                    need(explained.get(full, {}).get("action") in ("removed", "merged"), f"method {full} left the design without an entry in leaning")

    def _content(self):
        """Checks that the prose has every section and shows every generated part."""
        if self.content is None:
            return
        need = self.report.need
        found = re.findall(r'<section\s+data-section="([\w-]+)"', self.content)
        need(found == list(SECTIONS), f"content.html sections must be exactly, in order: {', '.join(SECTIONS)}; found: {', '.join(found)}")
        used = set(re.findall(r"\{\{([\w:-]+)\}\}", self.content))
        wanted = {f"flow:{f.get('id')}" for f in self.model.get("flows", [])}
        wanted |= {f"sequence:{s.get('id')}" for s in self.model.get("sequences", [])}
        wanted |= {"sources", "requirements", "scenarios", "leaning", "patterns_used", "patterns_discarded"}
        if self.classes:
            wanted |= {"class_diagram", "class_details", "relations"}
        for key, placeholder in (("constraints", "constraints"), ("errors", "errors"), ("layers", "layers")):
            if self.model.get(key):
                wanted.add(placeholder)
        for name in sorted(wanted - used):
            need(False, f"content.html does not use {{{{{name}}}}}")
        for name in sorted(used - wanted):
            need(False, f"content.html uses unknown or empty placeholder {{{{{name}}}}}")


def lean_candidates(model):
    """Lists the elements the second pass should question, each with the reason."""
    classes = {c["name"]: c for c in model.get("classes", []) if not c.get("existing")}
    relations = model.get("relations", [])
    found = []
    for name, item in classes.items():
        methods = [m for m in item.get("methods", []) if not m["name"].startswith("__")]
        attributes = item.get("attributes", [])
        callers = {
            ref.split(".")[0]
            for m in item.get("methods", [])
            for ref in m.get("used_by", [])
            if not ref.startswith(("flow:", "external:")) and ref.split(".")[0] != name
        }
        subtypes = [r["from"] for r in relations if r["to"] == name and r["kind"] in ("inherits", "implements")]
        if _has(item, *INTERFACES) and len(subtypes) <= 1:
            found.append((name, f"interface with {len(subtypes)} implementation in the design: is there a second one, or a real need to replace it?"))
        if len(methods) == 1 and not attributes and not _has(item, "function", *INTERFACES, *DATA):
            found.append((name, "one method and no state: could it be a function or a method of its caller?"))
        if len(callers) == 1 and len(methods) <= 1 and not _has(item, *INTERFACES, *DATA):
            found.append((name, f"used only by {next(iter(callers))}: could it live there?"))
        if not methods and len(attributes) <= 2 and not _has(item, "enum", "exception"):
            found.append((name, f"{len(attributes)} attribute(s) and no behavior: could they be parameters or fields of another class?"))
        for method in methods:
            users = method.get("used_by", [])
            if method.get("visibility") == "-" and len(users) == 1 and len(method.get("params", [])) <= 1:
                found.append((f"{name}.{method['name']}", "private with a single caller: does the split make it clearer?"))
            for param in method.get("params", []):
                if param.get("default") is not None:
                    found.append((f"{name}.{method['name']}({param['name']})", "optional parameter: does any caller pass it?"))
    for item in model.get("errors", []):
        twins = [e["name"] for e in model["errors"] if e is not item and e.get("action") == item.get("action")]
        if twins:
            found.append((item["name"], f"same caller action as {', '.join(twins)}: is a separate type needed?"))
    for item in model.get("patterns", {}).get("used", []):
        found.append((f"pattern {item['name']}", f"without it: {item.get('without', '?')} Is that really worse?"))
    return found


def sample_model():
    """Returns a minimal valid model."""
    reason = "because the design needs exactly this"
    return {
        "meta": {"title": "T", "language": "en", "type": "new", "subject": "t", "date": "2026-01-01", "status": "x", "scope": "x"},
        "sources": [{"id": "chat", "kind": "chat", "used_for": "request"}],
        "requirements": [{"id": "R1", "text": "run", "source": "chat", "covered_by": ["Runner.run"]}],
        "scenarios": [
            {"id": f"S{i}", "kind": kind, "situation": "s", "expected": "e", "handled_by": ["Runner.run"], "evidence": "assumed"}
            for i, kind in enumerate(SCENARIOS)
        ],
        "flows": [
            {
                "id": "main",
                "title": "Main",
                "nodes": [
                    {"id": "a", "kind": "start", "text": "a", "row": 0, "col": 0},
                    {"id": "b", "kind": "step", "text": "b", "row": 1, "col": 0, "implemented_by": ["Runner.run"]},
                    {"id": "c", "kind": "end", "text": "c", "row": 2, "col": 0},
                ],
                "edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "c"}],
            }
        ],
        "classes": [
            {
                "name": "Runner",
                "file": "runner.py",
                "row": 0,
                "col": 0,
                "responsibility": reason,
                "changes_when": reason,
                "why": reason,
                "keep_because": reason,
                "methods": [{"name": "run", "returns": "None", "does": "runs", "why": reason, "used_by": ["external:user"]}],
            }
        ],
        "patterns": {"discarded": [{"name": "Factory", "why": reason, "revisit": "second type"}]},
    }


if __name__ == "__main__":
    good = ModelChecker(sample_model()).run()
    assert not good.errors, good.errors

    def broken(change):
        """Applies a defect to the sample and returns the errors found."""
        model = copy.deepcopy(sample_model())
        change(model)
        return ModelChecker(model).run().errors

    runner = lambda m: m["classes"][0]
    defects = [
        lambda m: m["flows"][0]["edges"].pop(),
        lambda m: m["scenarios"].pop(),
        lambda m: runner(m).pop("keep_because"),
        lambda m: runner(m)["methods"][0].update(used_by=[]),
        lambda m: runner(m)["methods"][0].update(used_by=["Ghost.run"]),
        lambda m: runner(m)["methods"][0].update(params=[{"name": "x", "type": "int"}]),
        lambda m: runner(m)["methods"][0].update(raises=["BoomError"]),
        lambda m: m["requirements"][0].update(covered_by=["Nope"]),
        lambda m: m["classes"].append({**copy.deepcopy(runner(m)), "name": "Alone", "row": 1}),
        lambda m: m.update(constraints=[{"id": "ADR-1", "source": "chat", "statement": "s", "status": "accepted"}]),
        lambda m: m.update(errors=[{"name": "LostError", "when": "w", "action": "a"}]),
        lambda m: m.update(leaning=[{"element": "Runner", "action": "removed", "reason": "not needed any more"}]),
    ]
    for number, defect in enumerate(defects, start=1):
        assert broken(defect), f"defect {number} was not detected"
    smaller = ModelChecker(sample_model(), baseline={**sample_model(), "classes": [{"name": "Old", "methods": []}]}).run()
    assert any("Old left the design" in e for e in smaller.errors)
    print("model_checks: ok")
