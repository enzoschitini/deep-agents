import { el, icon } from "../../js/ui/dom.js";
import { logger } from "../../js/core/log.js";

const log = logger("parser:output");
const TOKEN = /("(?:\\.|[^"\\])*")(\s*:)?|\b(true|false|null)\b|(-?\d+(?:\.\d+)?)/g;

/** Colore o JSON sem HTML solto: cada pedaço vira um span com a sua classe. */
function highlight(json) {
  const out = [];
  let last = 0;
  for (const match of json.matchAll(TOKEN)) {
    if (match.index > last) out.push(json.slice(last, match.index));
    const [text, string, colon, word] = match;
    let kind = "num";
    if (string) kind = colon ? "key" : "str";
    else if (word) kind = word === "null" ? "nul" : "bool";
    out.push(el("span", { class: `pj-${kind}`, text: string && colon ? string : text }));
    if (string && colon) out.push(colon);
    last = match.index + text.length;
  }
  out.push(json.slice(last));
  return out;
}

/** Gaveta inferior do quadro: resultado da execução e JSON Schema gerado pelo desenho. */
export class OutputDock {
  constructor({ schema, onNotice }) {
    Object.assign(this, { schema, onNotice });
    this.tab = "risultato";
    this.result = null;
    this.error = null;
    this.running = false;
    this.node = el("section", { class: "po-dock", "aria-label": "Risultato", hidden: true });
  }

  get isOpen() {
    return !this.node.hidden;
  }

  open(tab = this.tab) {
    this.tab = tab;
    this.node.hidden = false;
    this.draw();
  }

  close() {
    this.node.hidden = true;
  }

  toggleSchema() {
    if (this.isOpen && this.tab === "schema") this.close();
    else this.open("schema");
  }

  start() {
    this.running = true;
    this.error = null;
    this.open("risultato");
  }

  finish(result) {
    this.running = false;
    this.result = result;
    this.error = null;
    this.open("risultato");
  }

  fail(message) {
    this.running = false;
    this.error = message;
    this.open("risultato");
  }

  refresh() {
    if (this.isOpen && this.tab === "schema") this.draw();
  }

  json() {
    return this.tab === "schema" ? JSON.stringify(this.schema.toJsonSchema(), null, 2) : JSON.stringify(this.result?.data ?? {}, null, 2);
  }

  draw() {
    try {
      const tabs = [["risultato", "Risultato"], ["schema", "JSON Schema"]].map(([key, text]) => el("button", {
        type: "button", role: "tab", class: "po-tab", text, "aria-selected": String(key === this.tab), onclick: () => this.open(key),
      }));
      const copy = el("button", { type: "button", class: "icon-btn", title: "Copia", "aria-label": "Copia", onclick: () => this.copy() }, icon("copy"));
      const close = el("button", { type: "button", class: "icon-btn", title: "Chiudi", "aria-label": "Chiudi", onclick: () => this.close() }, icon("x"));
      this.node.replaceChildren(
        el("header", { class: "po-head" }, el("div", { class: "po-tabs", role: "tablist" }, ...tabs), el("span", { class: "po-spacer" }), copy, close),
        this.tab === "schema" ? this.schemaBody() : this.resultBody());
    } catch (error) {
      log.error("gaveta não desenhada", error);
    }
  }

  schemaBody() {
    return el("div", { class: "po-body" }, el("pre", { class: "po-code" }, ...highlight(this.json())));
  }

  resultBody() {
    if (this.running) return el("div", { class: "po-body po-wait" }, el("span", { class: "mark working", "aria-hidden": "true" }), el("span", { text: "Analisi del testo in corso…" }));
    if (this.error) return el("div", { class: "po-body" }, el("div", { class: "po-line" }, el("span", { class: "po-status is-bad", text: "Esecuzione non riuscita" })), el("p", { class: "po-error", text: this.error }));
    const result = this.result;
    if (!result) return el("div", { class: "po-body po-wait", text: "Premi «Esegui» per vedere il risultato." });
    const parts = [`${result.usage.input} token in`, `${result.usage.output} out`, `${result.latency.toFixed(1)} s`, result.model.split(":").at(-1)];
    if (result.attempts > 1) parts.push(`${result.attempts} tentativi`);
    if (result.cost) parts.push(`$${result.cost.toFixed(4)}`);
    return el("div", { class: "po-body" },
      el("div", { class: "po-line" }, el("span", { class: "po-status is-ok", text: "Valido secondo lo schema" }), el("span", { class: "po-metrics", text: parts.join(" · ") })),
      el("pre", { class: "po-code" }, ...highlight(this.json())));
  }

  async copy() {
    try {
      await navigator.clipboard.writeText(this.json());
      this.onNotice("Copiato.");
    } catch (error) {
      log.error("cópia falhou", error);
      this.onNotice("Impossibile copiare.");
    }
  }
}
