import { el, icon } from "../../js/ui/dom.js";
import { logger } from "../../js/core/log.js";
import { DraftCard } from "./card.js";
import { STARTERS, modelById, money, platformById } from "./state.js";

const log = logger("content:feed");

const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;
const tool = (name, label, onclick) => el("button", { type: "button", class: "cf-tool", "aria-label": label, title: label, onclick }, icon(name, "icon-sm"));

function dot(color) {
  const node = el("span", { class: "cf-dot" });
  node.style.background = color;
  return node;
}

/** A conversa: tela inicial com o fluxo e os pontos de partida, o briefing de cada pedido e, abaixo, os rascunhos por canal. */
export class Feed {
  constructor({ draft, actions, onPick }) {
    Object.assign(this, { draft, actions, onPick });
    this.column = el("div", { class: "cf-col", role: "log", "aria-live": "polite", "aria-label": "Conversation" });
    this.node = el("div", { class: "cf" }, this.column);
    this.pending = null;
  }

  /** Redesenha tudo a partir da conversa guardada. */
  render() {
    try {
      const items = this.draft.messages.map((message) => this.message(message));
      this.column.replaceChildren(...(items.length || this.pending ? items : [this.empty()]));
      if (this.pending) this.column.append(this.pending.node);
    } catch (error) {
      log.error("conversa não desenhada", error);
    }
  }

  scrollToEnd(smooth = true) {
    requestAnimationFrame(() => this.node.scrollTo({ top: this.node.scrollHeight, behavior: smooth ? "smooth" : "auto" }));
  }

  empty() {
    const steps = [["1", "Write the idea"], ["2", "Pick the channels"], ["3", "Add sources", "optional"]];
    return el("section", { class: "cf-empty" },
      el("div", { class: "cf-orb", "aria-hidden": "true" }, el("span", { class: "cf-orb-core" })),
      el("h2", { class: "cf-empty-title", text: "What shall we write?" }),
      el("p", { class: "cf-empty-text", text: "One idea, every channel. Describe it below, choose where it goes and, if you like, ground it in your own documents." }),
      el("ol", { class: "cf-flow", "aria-label": "How it works" }, ...steps.map(([number, text, tag]) => el("li", { class: "cf-flow-step" },
        el("span", { class: "cf-flow-num", text: number }), el("span", { text }), tag && el("em", { class: "cf-flow-tag", text: tag })))),
      el("div", { class: "cf-starters" }, ...STARTERS.map((starter) => el("button", { type: "button", class: "cf-starter", onclick: () => this.onPick(starter) },
        el("span", { class: "cf-starter-title" }, el("strong", { text: starter.title }), icon("sparkle", "icon-sm cf-starter-icon")),
        el("span", { class: "cf-starter-text", text: starter.text }),
        el("span", { class: "cf-starter-dots", "aria-hidden": "true" }, ...starter.platforms.map((id) => dot(platformById(id).color)))))));
  }

  message(message) {
    if (message.role === "user") return this.brief(message);
    if (message.role === "note") return el("p", { class: "cf-note-line", text: message.text });
    return this.batch(message);
  }

  brief(message) {
    const extras = [message.platforms?.length && message.platforms.map((id) => platformById(id).short).join(" · "), message.sources && plural(message.sources, "source")].filter(Boolean);
    return el("article", { class: "cf-msg cf-user" },
      el("div", { class: "cf-bubble" }, el("span", { text: message.text }), extras.length > 0 && el("span", { class: "cf-bubble-meta", text: extras.join("  ·  ") })));
  }

  batch(batch) {
    const cards = batch.drafts.map((draft) => new DraftCard({
      batch, draft,
      onChange: () => this.actions.changed(),
      onCopy: (text) => this.actions.copy(text),
      onRepurpose: (platform) => this.actions.repurpose(batch, draft, platform),
      onRemove: () => this.actions.removeDraft(batch, draft),
    }));
    const grid = el("div", { class: "cf-grid", "data-count": String(cards.length) }, ...cards.map((card, index) => {
      card.node.style.setProperty("--i", String(index));
      if (batch.fresh) card.node.classList.add("is-fresh");
      return card.node;
    }));
    delete batch.fresh;
    const meta = [plural(batch.drafts.length, "draft"), modelById(batch.model).name, `${batch.seconds.toFixed(1)} s`, `~${money(batch.cost)}`].join(" · ");
    return el("article", { class: "cf-msg cf-ai", "data-id": batch.id },
      el("span", { class: "cf-avatar", "aria-hidden": "true" }, icon("sparkle", "icon-sm")),
      el("div", { class: "cf-ai-body" },
        el("p", { class: "cf-reply", text: batch.reply }),
        grid,
        el("div", { class: "cf-batch-foot" },
          el("span", { class: "cf-meta-line", text: meta, title: "Estimates for this preview" }),
          el("span", { class: "cf-foot-actions" },
            tool("retry", "Write everything again", () => this.actions.regenerate(batch)),
            tool("copy", "Copy all drafts", () => this.actions.copyAll(batch)),
            tool("trash", "Delete this result", () => this.actions.removeBatch(batch))))));
  }

  /** Mostra o cartão de "escrevendo" (um esqueleto por canal e a lista de fases). Devolve o controle para atualizar a fase e o progresso, ou removê-lo. */
  showPending({ platforms, phases }) {
    const percent = el("span", { class: "cf-percent" });
    const bar = el("span", { class: "cf-bar-fill" });
    const steps = phases.map((text) => el("li", { class: "cf-phase", text }));
    const skeletons = platforms.map((id, index) => {
      const platform = platformById(id);
      const node = el("div", { class: "cf-skeleton" }, el("span", { class: "cf-skeleton-head" }, dot(platform.color), el("strong", { text: platform.name })),
        ...[92, 100, 78, 96, 58].map((width) => el("span", { class: "cf-line", style: `width:${width}%` })));
      node.style.setProperty("--i", String(index));
      return node;
    });
    const node = el("article", { class: "cf-msg cf-ai cf-pending", "aria-busy": "true" },
      el("span", { class: "cf-avatar is-busy", "aria-hidden": "true" }, icon("sparkle", "icon-sm")),
      el("div", { class: "cf-ai-body" },
        el("ol", { class: "cf-phases", "aria-label": "Progress" }, ...steps),
        el("div", { class: "cf-grid", "data-count": String(skeletons.length) }, ...skeletons),
        el("div", { class: "cf-bar-row" }, el("span", { class: "cf-bar", "aria-hidden": "true" }, bar), percent)));
    const control = {
      node,
      phase: (_text, index) => steps.forEach((step, i) => { step.dataset.state = i < index ? "done" : i === index ? "now" : "next"; }),
      progress: (value) => { bar.style.transform = `scaleX(${value})`; percent.textContent = `${Math.round(value * 100)}%`; },
    };
    this.pending = control;
    this.column.querySelector(".cf-empty")?.remove();
    this.column.append(node);
    this.scrollToEnd();
    return { phase: control.phase, progress: control.progress, remove: () => { node.remove(); this.pending = null; } };
  }
}
