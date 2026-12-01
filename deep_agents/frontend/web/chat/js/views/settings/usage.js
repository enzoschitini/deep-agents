import { cost, count, seconds, tokens } from "../../core/format.js";
import { logger } from "../../core/log.js";
import { segmented } from "../../ui/controls.js";
import { el } from "../../ui/dom.js";
import { shortModel } from "../composer.js";
import { BarChart, periodLabel } from "./chart.js";

const log = logger("settings-usage");

const PERIODS = [["7d", "7 giorni"], ["30d", "30 giorni"], ["all", "Tutto"]];
const METRICS = {
  cost_usd: { name: "Costo", format: cost },
  total_tokens: { name: "Token", format: tokens },
  runs: { name: "Risposte", format: count },
};
const BUCKETS = { day: "giorno", week: "settimana", month: "mese" };

const plural = (value, one, many) => `${count(value)} ${value === 1 ? one : many}`;

function table(headings, rows) {
  return el("div", { class: "set-table" }, el("table", {},
    el("thead", {}, el("tr", {}, ...headings.map((text) => el("th", { text, scope: "col" })))),
    el("tbody", {}, ...rows.map((cells) => el("tr", {}, ...cells.map((cell) => el("td", {}, cell)))))));
}

/** Riepilogo dell'uso. `load(periodo)` restituisce i dati; una risposta superata viene ignorata. */
export class UsageSection {
  constructor({ prefs, actions }) {
    this.prefs = prefs;
    this.load = actions.loadUsage;
    this.period = prefs.get("usagePeriod", "7d");
    this.metric = prefs.get("usageMetric", "cost_usd");
    this.request = 0;
    this.data = null;
  }

  render(container) {
    this.content = el("div", { class: "usage-content" });
    container.append(
      el("div", { class: "usage-filters" }, segmented("Periodo", PERIODS, this.period, (period) => {
        this.period = period;
        this.prefs.set("usagePeriod", period);
        this.refresh();
      })),
      this.content);
    this.refresh();
  }

  async refresh() {
    const current = ++this.request;
    this.content.setAttribute("aria-busy", "true");
    if (!this.content.childElementCount) this.message("Calcolo in corso…");
    try {
      const data = await this.load(this.period);
      if (current !== this.request) return;
      this.data = data;
      this.draw();
    } catch (error) {
      if (current !== this.request) return;
      log.error("riepilogo non caricato", error);
      this.message(`Riepilogo non disponibile: ${error.message}`, () => this.refresh());
    }
    this.content.removeAttribute("aria-busy");
  }

  message(text, onRetry) {
    this.content.replaceChildren(el("div", { class: "usage-empty" }, el("p", { text }),
      onRetry && el("button", { type: "button", class: "btn", text: "Riprova", onclick: onRetry })));
  }

  draw() {
    try {
      const { totals, enabled } = this.data;
      const off = !enabled && el("p", { class: "set-note", text: "Il tracciamento è spento: i nuovi messaggi non vengono contati." });
      if (!totals.runs) {
        this.message("Nessun utilizzo registrato in questo periodo.");
        if (off) this.content.prepend(off);
        return;
      }
      this.content.replaceChildren(...[off, this.tiles(), this.chartBlock(), this.models(), this.tools(), this.footnote()].filter(Boolean));
    } catch (error) {
      log.error("riepilogo non disegnato", error);
      this.message("Non riesco a mostrare il riepilogo.");
    }
  }

  tiles() {
    const { totals, origins } = this.data;
    const tile = (label, value, detail) => el("div", { class: "tile" },
      el("span", { class: "tile-label", text: label }), el("strong", { class: "tile-value", text: value }),
      el("span", { class: "tile-detail", text: detail }));
    const from = [origins.web && `${count(origins.web)} dal web`, origins.cli && `${count(origins.cli)} dalla CLI`].filter(Boolean);
    if (totals.errors) from.push(plural(totals.errors, "errore", "errori"));
    return el("div", { class: "tiles" },
      tile("Costo stimato", cost(totals.cost_usd), [
        `in ${plural(totals.sessions, "conversazione", "conversazioni")}`,
        totals.unpriced_runs && `${plural(totals.unpriced_runs, "risposta", "risposte")} senza prezzo`,
      ].filter(Boolean).join(" · ")),
      tile("Token", tokens(totals.total_tokens),
        `${tokens(totals.input_tokens)} in ingresso (${tokens(totals.cache_read_tokens)} dalla cache) · ${tokens(totals.output_tokens)} in uscita`),
      tile("Risposte", count(totals.runs), from.join(" · ")),
      tile("Chiamate al modello", count(totals.llm_calls),
        `${plural(totals.tool_calls, "strumento", "strumenti")} · ${plural(totals.subagent_calls, "subagent", "subagent")}`));
  }

  chartBlock() {
    const { series, bucket } = this.data;
    const { name, format } = METRICS[this.metric];
    const title = `${name} per ${BUCKETS[bucket]}`;
    const chart = new BarChart({ series, bucket, metric: this.metric, format, title }).build();
    const data = el("details", { class: "usage-data" }, el("summary", { text: "Mostra tabella" }),
      table([BUCKETS[bucket].replace(/^./, (c) => c.toUpperCase()), "Costo", "Token", "Risposte"],
        series.filter((point) => point.runs).reverse().map((point) => [
          periodLabel(point.date, bucket), cost(point.cost_usd), tokens(point.total_tokens), count(point.runs)])));
    return el("section", { class: "set-group" },
      el("div", { class: "usage-chart-head" }, el("h2", { text: title }),
        segmented("Misura del grafico", Object.entries(METRICS).map(([key, value]) => [key, value.name]), this.metric, (metric) => {
          this.metric = metric;
          this.prefs.set("usageMetric", metric);
          this.draw();
        })),
      chart, data);
  }

  models() {
    const rows = this.data.by_model;
    const most = Math.max(...rows.map((item) => item.total_tokens), 1);
    return el("section", { class: "set-group" }, el("h2", { text: "Per modello" }),
      table(["Modello", "Risposte", "Token", "Costo"], rows.map((item) => {
        const meter = el("span", { class: "meter", "aria-hidden": "true" }, el("i"));
        meter.firstChild.style.width = `${(item.total_tokens / most) * 100}%`;
        return [el("div", { class: "model-cell" }, el("span", { text: shortModel(item.model), title: item.model }), meter),
          count(item.runs), tokens(item.total_tokens), cost(item.cost_usd)];
      })));
  }

  tools() {
    if (!this.data.by_tool.length) return null;
    return el("section", { class: "set-group" }, el("h2", { text: "Strumenti più usati" }),
      table(["Strumento", "Chiamate", "Errori", "Durata media"], this.data.by_tool.map((tool) => [
        tool.name, count(tool.calls), count(tool.errors), seconds(tool.avg_s)])));
  }

  footnote() {
    return el("p", { class: "set-note", text: "Dati dei tracciati salvati su questo computer (web e CLI). Il costo è una stima in dollari dalla tabella prezzi del progetto." });
  }
}
