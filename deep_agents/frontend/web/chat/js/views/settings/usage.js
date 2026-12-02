import { cost, count, seconds, tokens } from "../../core/format.js";
import { logger } from "../../core/log.js";
import { segmented } from "../../ui/controls.js";
import { el } from "../../ui/dom.js";
import { shortModel } from "../composer.js";
import { BarChart, periodLabel } from "./chart.js";

const log = logger("settings-usage");

const PERIODS = [["7d", "7 days"], ["30d", "30 days"], ["all", "All time"]];
const METRICS = {
  cost_usd: { name: "Cost", format: cost },
  total_tokens: { name: "Tokens", format: tokens },
  runs: { name: "Responses", format: count },
};
const BUCKETS = { day: "day", week: "week", month: "month" };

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
      el("div", { class: "usage-filters" }, segmented("Period", PERIODS, this.period, (period) => {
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
    if (!this.content.childElementCount) this.message("Calculating…");
    try {
      const data = await this.load(this.period);
      if (current !== this.request) return;
      this.data = data;
      this.draw();
    } catch (error) {
      if (current !== this.request) return;
      log.error("riepilogo non caricato", error);
      this.message(`Summary unavailable: ${error.message}`, () => this.refresh());
    }
    this.content.removeAttribute("aria-busy");
  }

  message(text, onRetry) {
    this.content.replaceChildren(el("div", { class: "usage-empty" }, el("p", { text }),
      onRetry && el("button", { type: "button", class: "btn", text: "Retry", onclick: onRetry })));
  }

  draw() {
    try {
      const { totals, enabled } = this.data;
      const off = !enabled && el("p", { class: "set-note", text: "Tracking is off: new messages are not counted." });
      if (!totals.runs) {
        this.message("No usage recorded in this period.");
        if (off) this.content.prepend(off);
        return;
      }
      this.content.replaceChildren(...[off, this.tiles(), this.chartBlock(), this.models(), this.tools(), this.footnote()].filter(Boolean));
    } catch (error) {
      log.error("riepilogo non disegnato", error);
      this.message("Can't show the summary.");
    }
  }

  tiles() {
    const { totals, origins } = this.data;
    const tile = (label, value, detail) => el("div", { class: "tile" },
      el("span", { class: "tile-label", text: label }), el("strong", { class: "tile-value", text: value }),
      el("span", { class: "tile-detail", text: detail }));
    const from = [origins.web && `${count(origins.web)} from the web`, origins.cli && `${count(origins.cli)} from the CLI`].filter(Boolean);
    if (totals.errors) from.push(plural(totals.errors, "error", "errors"));
    return el("div", { class: "tiles" },
      tile("Estimated cost", cost(totals.cost_usd), [
        `across ${plural(totals.sessions, "conversation", "conversations")}`,
        totals.unpriced_runs && `${plural(totals.unpriced_runs, "response", "responses")} without a price`,
      ].filter(Boolean).join(" · ")),
      tile("Tokens", tokens(totals.total_tokens),
        `${tokens(totals.input_tokens)} input (${tokens(totals.cache_read_tokens)} from cache) · ${tokens(totals.output_tokens)} output`),
      tile("Responses", count(totals.runs), from.join(" · ")),
      tile("Model calls", count(totals.llm_calls),
        `${plural(totals.tool_calls, "tool", "tools")} · ${plural(totals.subagent_calls, "subagent", "subagents")}`));
  }

  chartBlock() {
    const { series, bucket } = this.data;
    const { name, format } = METRICS[this.metric];
    const title = `${name} per ${BUCKETS[bucket]}`;
    const chart = new BarChart({ series, bucket, metric: this.metric, format, title }).build();
    const data = el("details", { class: "usage-data" }, el("summary", { text: "Show table" }),
      table([BUCKETS[bucket].replace(/^./, (c) => c.toUpperCase()), "Cost", "Tokens", "Responses"],
        series.filter((point) => point.runs).reverse().map((point) => [
          periodLabel(point.date, bucket), cost(point.cost_usd), tokens(point.total_tokens), count(point.runs)])));
    return el("section", { class: "set-group" },
      el("div", { class: "usage-chart-head" }, el("h2", { text: title }),
        segmented("Chart metric", Object.entries(METRICS).map(([key, value]) => [key, value.name]), this.metric, (metric) => {
          this.metric = metric;
          this.prefs.set("usageMetric", metric);
          this.draw();
        })),
      chart, data);
  }

  models() {
    const rows = this.data.by_model;
    const most = Math.max(...rows.map((item) => item.total_tokens), 1);
    return el("section", { class: "set-group" }, el("h2", { text: "By model" }),
      table(["Model", "Responses", "Tokens", "Cost"], rows.map((item) => {
        const meter = el("span", { class: "meter", "aria-hidden": "true" }, el("i"));
        meter.firstChild.style.width = `${(item.total_tokens / most) * 100}%`;
        return [el("div", { class: "model-cell" }, el("span", { text: shortModel(item.model), title: item.model }), meter),
          count(item.runs), tokens(item.total_tokens), cost(item.cost_usd)];
      })));
  }

  tools() {
    if (!this.data.by_tool.length) return null;
    return el("section", { class: "set-group" }, el("h2", { text: "Most used tools" }),
      table(["Tool", "Calls", "Errors", "Avg. duration"], this.data.by_tool.map((tool) => [
        tool.name, count(tool.calls), count(tool.errors), seconds(tool.avg_s)])));
  }

  footnote() {
    return el("p", { class: "set-note", text: "Data from traces saved on this computer (web and CLI). Cost is an estimate in US dollars from the project price table." });
  }
}
