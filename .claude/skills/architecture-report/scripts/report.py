"""Checks a design and builds its architecture report (one self-contained index.html).

How to use, with <source> being the folder that holds design.json and content.html:
    python report.py check <source>          lists errors and warnings
    python report.py lean <source>           lists what the second pass should question
    python report.py build <source>          checks and writes ../index.html
    python report.py shots <source> <out>    saves a PNG of each diagram, to look at

If design-pass1.json exists in <source>, check and build also compare the two passes.
Standard library only, no cost. Expected at the end of build: "report written to ...".
"""

import argparse
import html
import json
import logging
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from diagrams import DiagramError, attribute_text, class_diagram, flow_diagram, sequence_diagram, signature
from model_checks import SECTIONS, ModelChecker, lean_candidates

logger = logging.getLogger("architecture-report")
ASSETS = Path(__file__).resolve().parent.parent / "assets"
BROWSERS = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
)


class ReportError(Exception):
    """The report cannot be produced. Parameters: message."""


class ReportBuilder:
    """Turns a design model and its prose into HTML.

    Parameters:
        model: the parsed design.json.
        content: the text of content.html.
        baseline: the parsed first-pass model, or None.
    """

    def __init__(self, model, content, baseline=None):
        """Loads the labels of the report language."""
        self.model = model
        self.content = content
        self.baseline = baseline
        labels = json.loads((ASSETS / "labels.json").read_text(encoding="utf-8"))
        language = model["meta"]["language"].split("-")[0]
        self.labels = {**labels["en"], **labels.get(language, {}), **model.get("labels", {})}
        self.warnings = []

    def t(self, key):
        """Returns a label in the report language."""
        return self.labels.get(key, key)

    def figures(self):
        """Draws every diagram; returns {placeholder: svg}."""
        drawn = {}
        for flow in self.model.get("flows", []):
            svg, warnings = flow_diagram(flow["nodes"], flow["edges"], flow["title"])
            drawn[f"flow:{flow['id']}"] = svg
            self.warnings += [f"flow {flow['id']}: {w}" for w in warnings]
        if self.model.get("classes"):
            svg, warnings = class_diagram(self.model["classes"], self.model.get("relations", []), self.t("class-diagram"))
            drawn["class_diagram"] = svg
            self.warnings += [f"class diagram: {w}" for w in warnings]
        for sequence in self.model.get("sequences", []):
            drawn[f"sequence:{sequence['id']}"] = sequence_diagram(
                sequence["participants"], sequence["messages"], sequence.get("fragments", []), sequence["title"]
            )
        return drawn

    def build(self):
        """Returns the complete page."""
        parts = {name: self._figure(name, svg) for name, svg in self.figures().items()}
        parts.update(
            class_details=self._class_details(),
            relations=self._relations(),
            sources=self._sources(),
            requirements=self._requirements(),
            constraints=self._constraints(),
            scenarios=self._scenarios(),
            errors=self._errors(),
            layers=self._layers(),
            patterns_used=self._patterns_used(),
            patterns_discarded=self._patterns_discarded(),
            leaning=self._leaning(),
        )
        bodies = dict(re.findall(r'<section\s+data-section="([\w-]+)"\s*>(.*?)</section>', self.content, re.S))
        sections, entries = [], []
        for number, name in enumerate(SECTIONS, start=1):
            body = re.sub(r"\{\{([\w:-]+)\}\}", lambda m: parts[m.group(1)], bodies[name])
            title = html.escape(self.t(name))
            sections.append(f'<section id="{name}"><h2>{number}. {title}</h2>\n{body.strip()}\n</section>')
            entries.append(f'<li><a href="#{name}">{title}</a></li>')
        meta = self.model["meta"]
        facts = (
            f"{self.t('type')}: {self.t('type-' + meta['type'])} · {self.t('scope')}: {html.escape(meta['scope'])}"
            f" · {self.t('date')}: {meta['date']}"
        )
        page = (ASSETS / "page.html").read_text(encoding="utf-8")
        values = {
            "LANG": meta["language"],
            "TITLE": html.escape(meta["title"]),
            "FACTS": facts,
            "STATUS": html.escape(meta["status"]),
            "CONTENTS": html.escape(self.t("contents")),
            "NAV": "\n".join(entries),
            "BODY": "\n\n".join(sections),
            "STYLE": (ASSETS / "style.css").read_text(encoding="utf-8"),
        }
        return re.sub(r"%%(\w+)%%", lambda m: values[m.group(1)], page)

    def _figure(self, name, svg):
        """Wraps a diagram with its caption and legend."""
        caption = ""
        kind, _, key = name.partition(":")
        if kind == "class_diagram":
            caption = self.t("class-legend")
        else:
            group = self.model.get("flows" if kind == "flow" else "sequences", [])
            item = next((i for i in group if i["id"] == key), {})
            caption = item.get("caption") or item.get("title", "")
        return f'<figure class="{kind}"><div class="canvas">{svg}</div><figcaption>{html.escape(caption)}</figcaption></figure>'

    def _table(self, heads, rows):
        """Returns a scrollable table; cells are HTML."""
        if not rows:
            return f"<p>{self.t('none')}</p>"
        top = "".join(f"<th>{self.t(h)}</th>" for h in heads)
        lines = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
        return f'<div class="scroll"><table><tr>{top}</tr>{lines}</table></div>'

    @staticmethod
    def _e(value):
        """Escapes text and turns `code` marks into code tags."""
        return re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(str(value or ""), quote=False))

    def _id(self, item):
        """Returns an id that does not break at its hyphens."""
        return self._e(item["id"]).replace("-", "‑")

    def _refs(self, refs):
        """Returns references as code, linked to their class when there is one."""
        shown = []
        names = {c["name"] for c in self.model.get("classes", [])}
        nodes = {n["id"]: n["text"] for f in self.model.get("flows", []) for n in f["nodes"]}
        for ref in refs or []:
            if ref.startswith("flow:"):
                shown.append(f"{self.t('flow-step')} “{html.escape(nodes.get(ref[5:], ref[5:]))}”")
            elif ref.startswith("external:"):
                shown.append(html.escape(ref[9:].strip()))
            elif ref.split(".")[0] in names:
                shown.append(f'<a href="#class-{ref.split(".")[0]}"><code>{html.escape(ref)}</code></a>')
            else:
                shown.append(f"<code>{html.escape(ref)}</code>")
        return ", ".join(shown)

    def _class_details(self):
        """Documents each class, attribute, method and parameter."""
        out = []
        for item in self.model.get("classes", []):
            tag = f' <span class="tag">{self.t("existing")}</span>' if item.get("existing") else ""
            stereotype = f' <span class="file">«{html.escape(item["stereotype"])}»</span>' if item.get("stereotype") else ""
            out.append(f'<section class="class" id="class-{item["name"]}">')
            out.append(
                f'<h3>{html.escape(item["name"] + item.get("generic", ""))}{stereotype}'
                f' <span class="file">{html.escape(item["file"])}</span>{tag}</h3>'
            )
            for key, label in (
                ("responsibility", "responsibility"),
                ("changes_when", "changes-when"),
                ("why", "why-exists"),
                ("keep_because", "why-separate"),
                ("isolated_test", "isolated-test"),
            ):
                if item.get(key):
                    out.append(f"<p><strong>{self.t(label)}:</strong> {self._e(item[key])}</p>")
            if item.get("attributes"):
                rows = [
                    (f"<code>{html.escape(attribute_text(a))}</code>", self._e(a.get("why"))) for a in item["attributes"]
                ]
                out.append(f"<h4>{self.t('attributes')}</h4>{self._table(('attribute', 'why'), rows)}")
            if item.get("methods"):
                out.append(f"<h4>{self.t('methods')}</h4>")
                out += [self._method(m) for m in item["methods"]]
            out.append("</section>")
        return "\n".join(out)

    def _method(self, method):
        """Documents one method."""
        shown = html.escape(f"{method.get('visibility', '+')} {signature(method)}")
        out = [f'<div class="method"><p class="sig"><code>{shown}</code></p>']
        if method.get("does"):
            out.append(f"<p>{self._e(method['does'])}</p>")
        if any(p.get("why") for p in method.get("params", [])):
            rows = [
                (f"<code>{html.escape(p['name'])}</code>", f"<code>{html.escape(p.get('type', ''))}</code>", self._e(p.get("why")))
                for p in method["params"]
            ]
            out.append(self._table(("parameter", "type-of", "why"), rows))
        facts = []
        if method.get("returns_why"):
            facts.append((self.t("returns"), self._e(method["returns_why"])))
        if method.get("raises"):
            facts.append((self.t("raises"), ", ".join(f"<code>{html.escape(r)}</code>" for r in method["raises"])))
        if method.get("why"):
            facts.append((self.t("why"), self._e(method["why"])))
        if method.get("used_by"):
            facts.append((self.t("used-by"), self._refs(method["used_by"])))
        out.append("<dl>" + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in facts) + "</dl></div>")
        return "".join(out)

    def _relations(self):
        """Explains each line of the class diagram."""
        rows = [
            (
                f"<code>{html.escape(r['from'])}</code> → <code>{html.escape(r['to'])}</code>",
                self.t("rel-" + r["kind"]),
                self._e(r["why"]),
            )
            for r in self.model.get("relations", [])
        ]
        return self._table(("relation", "kind", "why"), rows)

    def _sources(self):
        """Lists what the design was based on."""
        rows = [
            (self._id(s), self._e(s["kind"]), f"<code>{html.escape(s.get('path', '—'))}</code>", self._e(s["used_for"]))
            for s in self.model.get("sources", [])
        ]
        return self._table(("id", "kind", "source", "used-for"), rows)

    def _requirements(self):
        """Lists the requirements and what covers each one."""
        rows = [
            (self._id(r), self._e(r["text"]), self._e(r["source"]), self._refs(r["covered_by"]))
            for r in self.model.get("requirements", [])
        ]
        return self._table(("id", "requirement", "source", "covered-by"), rows)

    def _constraints(self):
        """Lists ADRs and other binding decisions and how each is followed."""
        rows = []
        for item in self.model.get("constraints", []):
            how = item.get("not_applicable") or item.get("how")
            if item.get("conflict"):
                conflict = f"<br><strong>{self.t('conflict')}:</strong> {self._e(item['conflict'])}"
            else:
                conflict = ""
            rows.append(
                (self._id(item), self._e(item["statement"]), self._e(item["status"]), self._e(how) + conflict, self._refs(item.get("elements")))
            )
        return self._table(("id", "decision", "status", "how-followed", "where"), rows)

    def _scenarios(self):
        """Lists the scenarios grouped by kind."""
        rows = []
        for kind in ("main", "alternative", "edge", "failure", "operational"):
            for item in self.model.get("scenarios", []):
                if item["kind"] == kind:
                    expected = self._e(item["expected"])
                    if item.get("error"):
                        expected += f" (<code>{html.escape(item['error'])}</code>)"
                    rows.append(
                        (self._id(item), self.t("sc-" + kind), self._e(item["situation"]), expected, self._refs(item["handled_by"]), self.t("ev-" + item["evidence"]))
                    )
        return self._table(("id", "kind", "situation", "expected", "handled-by", "evidence"), rows)

    def _errors(self):
        """Shows the error hierarchy and what the caller does in each case."""
        items = self.model.get("errors", [])
        names = {e["name"] for e in items}
        children = {}
        for item in items:
            children.setdefault(item.get("parent") if item.get("parent") in names else None, []).append(item)
        lines = []

        def walk(parent, indent):
            """Writes one branch of the tree."""
            group = children.get(parent, [])
            for position, item in enumerate(group):
                last = position == len(group) - 1
                lines.append(f"{indent}{'└── ' if last else '├── '}{item['name']}")
                walk(item["name"], indent + ("    " if last else "│   "))

        walk(None, "")
        tree = f"<pre><code>{html.escape(chr(10).join(lines))}</code></pre>"
        rows = [(f"<code>{html.escape(e['name'])}</code>", self._e(e["when"]), self._e(e["action"])) for e in items]
        return tree + self._table(("error", "when", "caller-action"), rows)

    def _layers(self):
        """Shows the dependency rule."""
        rows = []
        for layer in self.model.get("layers", []):
            members = [c["name"] for c in self.model.get("classes", []) if c.get("layer") == layer["name"]]
            rows.append((self._e(layer["name"]), self._refs(members), self._e(", ".join(layer.get("may_use", [])) or "—"), self._e(layer.get("why"))))
        return self._table(("layer", "class-names", "may-use", "why"), rows)

    def _patterns_used(self):
        """Lists the patterns used."""
        rows = [
            (self._e(p["name"]), self._refs(p["where"]), self._e(p["signal"]), self._e(p["without"]))
            for p in self.model.get("patterns", {}).get("used", [])
        ]
        return self._table(("pattern", "where", "signal", "without"), rows)

    def _patterns_discarded(self):
        """Lists the patterns considered and rejected."""
        rows = [
            (self._e(p["name"]), self._e(p["why"]), self._e(p["revisit"]))
            for p in self.model.get("patterns", {}).get("discarded", [])
        ]
        return self._table(("pattern", "why-not", "revisit"), rows)

    def _leaning(self):
        """Shows what the second pass removed, merged and kept."""
        out = ""
        if self.baseline:
            rows = []
            for label, count in (
                ("class-names", lambda m: len([c for c in m.get("classes", []) if not c.get("existing")])),
                ("methods", lambda m: sum(len(c.get("methods", [])) for c in m.get("classes", []) if not c.get("existing"))),
                ("raises", lambda m: len(m.get("errors", []))),
                ("requirements", lambda m: len(m.get("requirements", []))),
                ("scenarios", lambda m: len(m.get("scenarios", []))),
            ):
                rows.append((self.t(label), count(self.baseline), count(self.model)))
            out = self._table(("measure", "first-pass", "second-pass"), rows)
        rows = []
        for item in self.model.get("leaning", []):
            action = self.t("lean-" + item["action"])
            if item.get("into"):
                action += f" → {self._refs([item['into']])}"
            rows.append((f"<code>{html.escape(item['element'])}</code>", action, self._e(item["reason"])))
        return out + self._table(("element", "decision", "reason"), rows)


def load(source):
    """Reads the files of a source folder; returns (model, content, baseline)."""
    folder = Path(source)
    try:
        model = json.loads((folder / "design.json").read_text(encoding="utf-8"))
        content_file, first_pass = folder / "content.html", folder / "design-pass1.json"
        content = content_file.read_text(encoding="utf-8") if content_file.exists() else None
        baseline = json.loads(first_pass.read_text(encoding="utf-8")) if first_pass.exists() else None
    except json.JSONDecodeError as error:
        raise ReportError(f"invalid JSON in {folder}: {error}") from error
    except OSError as error:
        raise ReportError(str(error)) from error
    return model, content, baseline


def check(source):
    """Prints the findings; returns the number of errors."""
    model, content, baseline = load(source)
    report = ModelChecker(model, content, baseline).run()
    if not report.errors:
        builder = ReportBuilder(model, content or "", baseline)
        builder.figures()
        report.warnings += builder.warnings
    for text in report.errors:
        print(f"ERROR   {text}")
    for text in report.warnings:
        print(f"WARNING {text}")
    if content is None:
        print("NOTE    content.html does not exist yet; only the model was checked")
    if baseline is None:
        print("NOTE    design-pass1.json does not exist yet; the two passes were not compared")
    print(f"{len(report.errors)} errors, {len(report.warnings)} warnings")
    return len(report.errors)


def lean(source):
    """Prints what the second pass should question."""
    model, _, _ = load(source)
    found = lean_candidates(model)
    for name, question in found:
        print(f"{name}: {question}")
    print(f"{len(found)} candidates")
    return 0


def build(source):
    """Checks the design and writes index.html next to the source folder."""
    if check(source):
        print("report not written: fix the errors first")
        return 1
    model, content, baseline = load(source)
    if content is None:
        raise ReportError("content.html is missing")
    target = Path(source).resolve().parent / "index.html"
    target.write_text(ReportBuilder(model, content, baseline).build(), encoding="utf-8", newline="\n")
    print(f"report written to {target}")
    return 0


def shots(source, out):
    """Saves a PNG of each diagram using a headless browser."""
    browser = next((b for b in BROWSERS if Path(b).exists()), None)
    if browser is None:
        raise ReportError("no Edge or Chrome found; open index.html and look at the diagrams instead")
    model, content, baseline = load(source)
    builder = ReportBuilder(model, content or "", baseline)
    style = (ASSETS / "style.css").read_text(encoding="utf-8")
    folder = Path(out).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        for name, svg in builder.figures().items():
            width, height = (int(v) for v in re.search(r'width="(\d+)" height="(\d+)"', svg).groups())
            page = Path(temporary) / "figure.html"
            kind = name.partition(":")[0]
            page.write_text(
                f'<!doctype html><meta charset="utf-8"><style>{style}</style><body><figure class="{kind}"><div class="canvas">{svg}</div></figure>',
                encoding="utf-8",
            )
            image = folder / f"{name.replace(':', '-')}.png"
            command = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={temporary}/profile"]
            command += [f"--window-size={width + 60},{height + 70}", f"--screenshot={image}", page.as_uri()]
            subprocess.run(command, capture_output=True, timeout=90, check=False)
            print(f"{image} ({width}x{height})" if image.exists() else f"could not save {image}")
    return 0


def main(argv):
    """Runs one command; returns the exit code."""
    parser = argparse.ArgumentParser(description="Architecture report tools")
    parser.add_argument("command", choices=("check", "lean", "build", "shots"))
    parser.add_argument("source", help="folder with design.json and content.html")
    parser.add_argument("out", nargs="?", default="shots", help="folder for the images of 'shots'")
    parser.add_argument("--log-level", default="WARNING", choices=("DEBUG", "INFO", "WARNING", "ERROR"))
    arguments = parser.parse_args(argv)
    logging.basicConfig(level=arguments.log_level)
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if arguments.command == "shots":
            return shots(arguments.source, arguments.out)
        code = {"check": check, "lean": lean, "build": build}[arguments.command](arguments.source)
        return 1 if code else 0
    except (ReportError, DiagramError) as error:
        logger.error("%s", error)
        return 2
    except (KeyError, TypeError, AttributeError) as error:
        logger.error("design.json does not follow references/model-schema.md (%s: %s)", type(error).__name__, error)
        logger.debug("details", exc_info=True)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
