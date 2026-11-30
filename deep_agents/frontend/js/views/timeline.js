import { DEBUG, logger } from "../core/log.js";
import { el, icon } from "../ui/dom.js";

const log = logger("timeline");

const KIND_ICON = { skill: "sparkle", todos: "list", async_task: "bot", file: "wrench", code_eval: "wrench", model_call: "bot", summarization: "list" };
const AGENT_KINDS = new Set(["subagent", "subagent_dynamic"]);
const TOOL_KINDS = new Set(["tool", "code_eval", "async_task"]);

const plural = (count, one, many) => `${count} ${count === 1 ? one : many}`;

/** Blocco "Passaggi" di una risposta: albero delle attività per `parent_id`, pensieri e ragionamento. */
export class ActivityTimeline {
  constructor(markdown, debug = DEBUG) {
    this.markdown = markdown;
    this.debug = debug;
    this.items = new Map();
    this.counts = { agents: 0, tools: 0, notes: 0 };
    this.hasPrimary = false;
    this.startedAt = performance.now();
    this.reasoningBlock = null;
    this.title = el("span", { class: "timeline-title", text: "Sto pensando…" });
    this.head = el("button", { type: "button", class: "timeline-head", "aria-expanded": "true", onclick: () => this.toggle() },
      this.title, icon("chevron", "icon-sm"));
    this.body = el("div", { class: "timeline-body" });
    this.node = el("div", { class: "timeline open running only-secondary" }, this.head, this.body);
    this.node.hidden = true;
  }

  get empty() {
    return this.node.hidden;
  }

  toggle(open = !this.node.classList.contains("open")) {
    this.node.classList.toggle("open", open);
    this.head.setAttribute("aria-expanded", String(open));
  }

  reveal(visibility) {
    this.node.hidden = false;
    if (visibility === "primary") {
      this.hasPrimary = true;
      this.node.classList.remove("only-secondary");
    }
  }

  upsert(event) {
    try {
      let item = this.items.get(event.id);
      if (!item) {
        if (event.visibility === "debug" && !this.debug) return;
        item = this.create(event);
        this.items.set(event.id, item);
        const parent = this.items.get(event.parent_id);
        (parent ? parent.children : this.body).append(item.node);
        if (AGENT_KINDS.has(event.kind)) this.counts.agents += 1;
        else if (TOOL_KINDS.has(event.kind)) this.counts.tools += 1;
      } else if (event.phase === "start" && event.label) {
        item.label.textContent = event.label;
      }
      this.reveal(event.visibility || "primary");
      if (event.phase === "start" && (event.visibility || "primary") === "primary" && event.label) this.title.textContent = event.label;
      if (event.phase === "error") this.finish(item, event, event.error || "errore");
      else if (event.phase === "end" || event.phase === "info") this.finish(item, event, null);
    } catch (error) {
      log.error("passaggio non disegnato", event, error);
    }
  }

  create(event) {
    const isAgent = AGENT_KINDS.has(event.kind);
    const iconName = isAgent ? "bot" : KIND_ICON[event.kind] || (/search/.test(event.name || "") ? "globe" : "wrench");
    const label = el("span", { class: "step-label", text: event.label || (isAgent ? "al lavoro" : "in uso") });
    const time = el("span", { class: "step-time" });
    const state = el("span", { class: "step-state" }, el("span", { class: "spinner" }));
    const row = el("div", { class: "step" },
      el("span", { class: "step-icon" }, icon(iconName)),
      el("span", { class: "step-name", text: event.name || event.kind }), label, time, state);
    const children = el("div", { class: "children" });
    const node = el("div", { class: "act", "data-vis": event.visibility || "primary" }, row, children);
    return { node, row, label, time, state, children, done: false };
  }

  finish(item, event, error) {
    item.done = true;
    item.state.replaceChildren(icon(error ? "x" : "check", error ? "bad" : "ok"));
    if (event.duration_s != null) item.time.textContent = `${Number(event.duration_s).toFixed(1)} s`;
    const tip = error || event.summary;
    if (tip) item.row.title = String(tip);
  }

  fold(title, iconName, visibility) {
    const body = el("div", { class: "fold-body" });
    const node = el("details", { class: "fold", "data-vis": visibility },
      el("summary", {}, el("span", { class: "step-icon" }, icon(iconName)), el("span", { text: title })), body);
    this.body.append(node);
    this.reveal(visibility);
    return body;
  }

  thought(text) {
    try {
      if (!text.trim()) return;
      this.fold("Nota intermedia", "sparkle", "primary").append(this.markdown.render(text));
      this.counts.notes += 1;
    } catch (error) {
      log.error("nota intermedia non disegnata", error);
    }
  }

  reasoning(id, delta) {
    try {
      if (this.reasoningBlock?.id !== id) {
        const body = this.fold("Ragionamento", "clock", "secondary");
        body.classList.add("plain");
        this.reasoningBlock = { id, body };
      }
      this.reasoningBlock.body.textContent += delta;
    } catch (error) {
      log.error("ragionamento non disegnato", error);
    }
  }

  summary() {
    const seconds = ((performance.now() - this.startedAt) / 1000).toFixed(1).replace(".", ",");
    const parts = [];
    if (this.counts.agents) parts.push(plural(this.counts.agents, "subagent", "subagent"));
    if (this.counts.tools) parts.push(plural(this.counts.tools, "strumento", "strumenti"));
    if (!parts.length) parts.push("Passaggi");
    return [...parts, `${seconds} s`].join(" · ");
  }

  close(ok) {
    try {
      for (const item of this.items.values()) {
        if (!item.done) item.state.replaceChildren(icon(ok ? "check" : "x", ok ? "ok" : "bad"));
        item.done = true;
      }
      this.node.classList.remove("running");
      this.title.textContent = this.summary();
      this.toggle(false);
    } catch (error) {
      log.error("passaggi non chiusi", error);
    }
  }
}
