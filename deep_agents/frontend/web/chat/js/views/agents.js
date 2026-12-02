import { logger } from "../core/log.js";
import { byId, el, icon, iconButton } from "../ui/dom.js";

const log = logger("agents");

export const agentBadge = (name, className = "") =>
  el("span", { class: `agent-badge ${className}`.trim(), "aria-hidden": "true", text: (name || "?").trim().slice(0, 1).toUpperCase() });

/**
 * Agent in use (header button) plus one dialog with two modes: "switch" (list on the left, preview of the
 * highlighted agent on the right, then "Use this agent") and "details" (only the current agent).
 * `onUse(id)` performs the switch and resolves true on success; `isBusy()` says whether a reply is running.
 */
export class AgentPicker {
  constructor({ api, onUse, isBusy }) {
    Object.assign(this, { api, onUse, isBusy });
    this.catalog = [];
    this.fallback = "";
    this.current = "";
    this.details = new Map();
    this.selected = "";
    this.hovered = "";
    this.token = 0;
    this.button = byId("agentBtn");
    this.infoButton = byId("agentInfoBtn");
    this.node = byId("agentDialog");
    this.button.addEventListener("click", () => this.open("switch"));
    this.infoButton.addEventListener("click", () => this.open("details"));
    this.node.addEventListener("click", (event) => { if (event.target === this.node) this.close(); });
    this.renderTrigger();
  }

  get multiple() {
    return this.catalog.length > 1;
  }

  entry(id) {
    return this.catalog.find((agent) => agent.id === id) ?? { id, name: id, description: "", model: "" };
  }

  async load() {
    try {
      const data = await this.api.agents();
      this.catalog = data.agents ?? [];
      this.fallback = data.default ?? this.catalog[0]?.id ?? "";
    } catch (error) {
      log.error("agent catalog not loaded", error);
      this.catalog = [];
    }
    this.renderTrigger();
  }

  setCurrent(id) {
    if (id === this.current) return;
    this.current = id;
    this.renderTrigger();
  }

  renderTrigger() {
    const id = this.current || this.fallback;
    const agent = this.entry(id);
    this.button.hidden = !id;
    this.infoButton.hidden = !id;
    this.button.replaceChildren(agentBadge(agent.name), el("span", { class: "agent-name", text: agent.name }), icon("chevron", "icon-sm"));
    this.button.setAttribute("aria-label", `Agent: ${agent.name}. Change agent`);
    this.button.title = "Change agent";
    this.button.setAttribute("aria-haspopup", "dialog");
  }

  async detail(id) {
    if (this.details.has(id)) return this.details.get(id);
    try {
      const detail = await this.api.agent(id);
      this.details.set(id, detail);
      return detail;
    } catch (error) {
      log.error(`details of ${id} not loaded`, error);
      return null;
    }
  }

  open(mode) {
    try {
      if (!this.current) this.current = this.fallback;
      this.selected = this.current;
      this.hovered = "";
      this.render(mode);
      if (!this.node.open) this.node.showModal();
      this.focusStart();
    } catch (error) {
      log.error("agent dialog not opened", error);
    }
  }

  close() {
    if (this.node.open) this.node.close();
  }

  focusStart() {
    (this.node.querySelector('.agent-option[aria-selected="true"]') ?? this.node.querySelector(".agent-close"))?.focus();
  }

  render(mode) {
    this.mode = mode;
    const switching = mode === "switch";
    this.preview = el("section", { class: "agent-preview", "aria-live": "polite", tabindex: "-1" });
    this.note = el("p", { class: "agent-note" });
    this.confirm = el("button", { type: "button", class: "btn btn-primary", onclick: () => this.use() });
    const actions = switching
      ? [el("button", { type: "button", class: "btn", text: "Cancel", onclick: () => this.close() }), this.confirm]
      : [el("button", { type: "button", class: "btn", text: "Switch agent…", onclick: () => this.open("switch") }),
        el("button", { type: "button", class: "btn btn-primary", text: "Close", onclick: () => this.close() })];
    this.node.replaceChildren(
      el("div", { class: "agent-head" },
        el("h2", { id: "agentDialogTitle", text: switching ? "Choose an agent" : "Agent details" }),
        iconButton("x", "Close", "icon-btn agent-close", () => this.close())),
      el("div", { class: "agent-body", "data-mode": mode }, switching && this.listNode(), this.preview),
      el("div", { class: "agent-foot" }, switching ? this.note : el("p", { class: "agent-note" }), el("div", { class: "agent-actions" }, ...actions)));
    this.node.setAttribute("aria-labelledby", "agentDialogTitle");
    this.node.dataset.mode = mode;
    this.refresh();
  }

  listNode() {
    const list = el("div", { class: "agent-list", role: "listbox", "aria-label": "Agents" },
      ...this.catalog.map((agent) => this.option(agent)));
    list.addEventListener("keydown", (event) => this.onKey(event));
    list.addEventListener("pointerleave", () => this.hover(""));
    return list;
  }

  option(agent) {
    const inUse = agent.id === this.current;
    const node = el("button", {
      type: "button", class: "agent-option", role: "option", "data-id": agent.id,
      "aria-selected": String(agent.id === this.selected), tabindex: agent.id === this.selected ? "0" : "-1",
      onclick: () => this.select(agent.id), onfocus: () => this.select(agent.id), onpointerenter: () => this.hover(agent.id),
    },
    agentBadge(agent.name),
    el("span", { class: "agent-option-text" }, el("span", { class: "agent-option-name", text: agent.name }),
      el("span", { class: "agent-option-desc", text: agent.description })),
    inUse && el("span", { class: "agent-pill", text: "In use" }));
    return node;
  }

  options() {
    return [...this.node.querySelectorAll(".agent-option")];
  }

  select(id) {
    if (this.selected === id) return;
    this.selected = id;
    this.hovered = "";
    this.refresh();
  }

  hover(id) {
    if (this.hovered === id) return;
    this.hovered = id;
    this.refresh({ list: false });
  }

  refresh({ list = true } = {}) {
    if (list) {
      for (const node of this.options()) {
        const on = node.dataset.id === this.selected;
        node.setAttribute("aria-selected", String(on));
        node.tabIndex = on ? 0 : -1;
      }
    }
    this.paintPreview(this.hovered || this.selected);
    this.paintFooter();
  }

  paintFooter() {
    if (this.mode !== "switch") return;
    const target = this.entry(this.selected);
    const same = this.selected === this.current;
    const busy = Boolean(this.isBusy?.());
    this.confirm.textContent = same ? "Currently in use" : "Use this agent";
    this.confirm.disabled = same || busy;
    if (!this.multiple) this.note.textContent = `${target.name} is the only agent available for now. Other agents will show up here.`;
    else if (same) this.note.textContent = "This agent is already in use.";
    else if (busy) this.note.textContent = "Wait for the current reply to finish before switching.";
    else {
      this.note.textContent = `Switching opens a new chat with ${target.name}. Your current chat with ${this.entry(this.current).name} stays saved and comes back when you switch back.`;
    }
  }

  async paintPreview(id) {
    const token = ++this.token;
    const summary = this.entry(id);
    const cached = this.details.get(id);
    if (!cached) this.preview.replaceChildren(this.previewHead(summary), el("p", { class: "agent-loading", text: "Loading details…" }));
    const detail = cached ?? await this.detail(id);
    if (token !== this.token) return;
    if (!detail) {
      this.preview.replaceChildren(this.previewHead(summary), el("p", { class: "agent-error", text: "Could not load the details of this agent." }));
      return;
    }
    this.preview.replaceChildren(this.previewHead(detail), ...this.sections(detail));
  }

  previewHead(agent) {
    return el("header", { class: "agent-preview-head" },
      agentBadge(agent.name, "agent-badge-lg"),
      el("div", { class: "agent-preview-title" },
        el("h3", { text: agent.name }),
        el("p", { class: "agent-meta" }, agent.model && el("span", { text: `Model: ${agent.model}` }),
          agent.id === this.current && el("span", { class: "agent-pill", text: "In use" }))),
      agent.description && el("p", { class: "agent-desc", text: agent.description }));
  }

  sections(detail) {
    const list = (items, row) => el("ul", { class: "agent-items" }, ...items.map(row));
    const row = (name, description) => el("li", {}, el("code", { text: name }), description && el("span", { text: description }));
    const section = (title, items, body) => items.length && el("section", { class: "agent-section" },
      el("h4", {}, title, el("span", { class: "agent-count", text: String(items.length) })), body);
    return [
      section("Tools", detail.tools, list(detail.tools, (tool) => row(tool.name, tool.description))),
      section("Skills", detail.skills, list(detail.skills, (skill) => row(skill.name, skill.description))),
      section("Sub-agents", detail.subagents, list(detail.subagents, (sub) => row(sub.name, sub.description))),
      el("details", { class: "agent-section agent-prompt", open: true },
        el("summary", { text: "System prompt" }),
        el("pre", { tabindex: "0", "aria-label": "System prompt", text: detail.system_prompt || "(empty)" })),
    ].filter(Boolean);
  }

  onKey(event) {
    const nodes = this.options();
    const index = nodes.indexOf(document.activeElement);
    const moves = { ArrowDown: 1, ArrowUp: -1 };
    if (event.key in moves) {
      event.preventDefault();
      nodes[(index + moves[event.key] + nodes.length) % nodes.length]?.focus();
    } else if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      nodes.at(event.key === "Home" ? 0 : -1)?.focus();
    } else if (event.key === "Enter") {
      event.preventDefault();
      this.use();
    }
  }

  async use() {
    if (this.mode !== "switch" || this.selected === this.current || this.isBusy?.()) return;
    this.confirm.disabled = true;
    const ok = await this.onUse(this.selected);
    if (ok) this.close();
    else this.paintFooter();
  }
}
