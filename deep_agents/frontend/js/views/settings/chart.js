import { el } from "../../ui/dom.js";

const LOCALE = "it-IT";

export function niceCeiling(value) {
  if (!(value > 0)) return 1;
  const power = 10 ** Math.floor(Math.log10(value));
  const step = [1, 2, 2.5, 5, 10].find((factor) => factor * power >= value);
  return step * power;
}

export function periodLabel(iso, bucket) {
  const date = new Date(`${iso}T12:00:00`);
  if (bucket === "month") return date.toLocaleDateString(LOCALE, { month: "short", year: "numeric" });
  const day = date.toLocaleDateString(LOCALE, { day: "numeric", month: "short" });
  return bucket === "week" ? `sett. del ${day}` : day;
}

/** Grafico a barre di una sola misura: una colonna per periodo, con valore al passaggio o con la tastiera. */
export class BarChart {
  constructor({ series, bucket, metric, format, title }) {
    Object.assign(this, { series, bucket, metric, format, title });
  }

  build() {
    const values = this.series.map((point) => point[this.metric] || 0);
    const top = niceCeiling(Math.max(...values, 0));
    const tip = el("div", { class: "chart-tip", role: "status" });
    tip.hidden = true;
    const columns = el("div", { class: "chart-columns" });
    columns.append(...this.series.map((point, index) => this.column(point, values[index], top, tip)));
    columns.addEventListener("pointerleave", () => { tip.hidden = true; });
    const grid = el("div", { class: "chart-grid", "aria-hidden": "true" },
      ...[top, top / 2, 0].map((value) => el("div", { class: "chart-line" }, el("span", { text: this.format(value) }))));
    return el("figure", { class: "chart", "aria-label": this.title },
      el("div", { class: "chart-plot" }, grid, columns, tip), this.axis());
  }

  column(point, value, top, tip) {
    const text = `${periodLabel(point.date, this.bucket)}: ${this.format(point[this.metric])}`;
    const bar = el("span", { class: "chart-bar" });
    bar.style.height = value > 0 ? `max(2px, ${(value / top) * 100}%)` : "0";
    const column = el("button", { type: "button", class: "chart-column", "aria-label": text, "data-value": String(value) }, bar);
    const show = () => {
      tip.textContent = text;
      tip.hidden = false;
      const half = tip.offsetWidth / 2;
      const plot = column.parentElement;
      const center = plot.offsetLeft + column.offsetLeft + column.offsetWidth / 2;
      tip.style.left = `${Math.max(half, Math.min(center, plot.offsetLeft + plot.offsetWidth - half))}px`;
    };
    column.addEventListener("pointerenter", show);
    column.addEventListener("focus", show);
    column.addEventListener("blur", () => { tip.hidden = true; });
    return column;
  }

  axis() {
    const last = this.series.length - 1;
    const marks = [...new Set([0, Math.round(last / 2), last])].filter((index) => index >= 0);
    return el("div", { class: "chart-axis", "aria-hidden": "true" },
      ...marks.map((index) => el("span", { text: periodLabel(this.series[index].date, this.bucket) })));
  }
}
