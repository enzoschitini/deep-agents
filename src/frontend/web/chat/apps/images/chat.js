import { el, icon } from "../../js/ui/dom.js";
import { logger } from "../../js/core/log.js";
import { artUrl } from "./art.js";
import { artOptions } from "./simulate.js";
import { SUGGESTIONS, modelById, money, styleById } from "./state.js";

const log = logger("images:chat");

const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;
const iconButton = (name, label, onclick) => el("button", { type: "button", class: "ic-tool", "aria-label": label, title: label, onclick }, icon(name, "icon-sm"));

/** Pontinhos de brilho (posições espalhadas e atrasos diferentes) para o carregamento e a revelação. */
function twinkles(count) {
  return Array.from({ length: count }, (_, i) => {
    const spark = el("span", { class: "ic-twinkle" });
    spark.style.cssText = `--x:${(13 + ((i * 37) % 76))}%;--y:${(11 + ((i * 53) % 74))}%;--d:${(i * 0.37).toFixed(2)}s;--s:${6 + (i % 3) * 3}px`;
    return spark;
  });
}

function burst() {
  const node = el("span", { class: "ic-burst", "aria-hidden": "true" });
  for (let i = 0; i < 12; i++) {
    const particle = el("span", { class: "ic-particle" });
    const angle = (i / 12) * Math.PI * 2;
    particle.style.cssText = `--dx:${Math.round(Math.cos(angle) * (60 + (i % 3) * 22))}px;--dy:${Math.round(Math.sin(angle) * (60 + (i % 3) * 22))}px;--delay:${(i % 4) * 0.04}s`;
    node.append(particle);
  }
  return node;
}

/** A conversa: tela inicial com sugestões, mensagens do usuário, respostas com as imagens e o cartão de "gerando". */
export class Thread {
  constructor({ draft, actions, onPick }) {
    Object.assign(this, { draft, actions, onPick });
    this.column = el("div", { class: "ic-col", role: "log", "aria-live": "polite", "aria-label": "Conversation" });
    this.node = el("div", { class: "ic" }, this.column);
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
    return el("section", { class: "ic-empty" },
      el("div", { class: "ic-orb", "aria-hidden": "true" }, el("span", { class: "ic-orb-core" }), ...twinkles(6)),
      el("h2", { class: "ic-empty-title", text: "What shall we create?" }),
      el("p", { class: "ic-empty-text", text: "Describe an image and watch it appear. Tune the size, style and model on the right." }),
      el("div", { class: "ic-suggest" }, ...SUGGESTIONS.map((text, index) => el("button", { type: "button", class: "ic-suggestion", onclick: () => this.onPick(text) },
        el("img", { class: "ic-suggestion-art", alt: "", loading: "lazy", src: artUrl(`suggest-${index}`, { prompt: text, seed: 100 + index, width: 480, height: 320, detail: 0.6 }) }),
        el("span", { class: "ic-suggestion-text", text }),
        icon("sparkle", "icon-sm ic-suggestion-icon")))));
  }

  message(message) {
    if (message.role === "user") return el("article", { class: "ic-msg ic-user" }, el("div", { class: "ic-bubble", text: message.text }));
    if (message.role === "note") return el("p", { class: "ic-note", text: message.text });
    return this.answer(message);
  }

  answer(message) {
    const entries = message.images.map((image) => ({ image, message }));
    const first = message.images[0];
    const grid = el("div", { class: "ic-grid", "data-count": String(message.images.length) }, ...entries.map((entry, index) => this.card(entry, index, message.fresh)));
    grid.style.setProperty("--ar", String(first.width / first.height));
    const { config } = message;
    const meta = [plural(message.images.length, "image"), `${first.width} × ${first.height}`, modelById(config.model).name, `${message.seconds.toFixed(1)} s`, money(message.cost)].join(" · ");
    const node = el("article", { class: "ic-msg ic-ai", "data-id": message.id },
      el("span", { class: "ic-avatar", "aria-hidden": "true" }, icon("sparkle", "icon-sm")),
      el("div", { class: "ic-ai-body" },
        el("p", { class: "ic-reply", text: message.reply }),
        grid,
        message.revised && message.revised !== message.prompt && el("details", { class: "ic-revised" },
          el("summary", {}, icon("wand", "icon-sm"), el("span", { text: "Prompt the model used" })),
          el("p", { text: message.revised })),
        el("div", { class: "ic-foot" },
          el("span", { class: "ic-meta", text: meta }),
          el("span", { class: "ic-foot-actions" },
            iconButton("retry", "Generate again", () => this.actions.regenerate(message)),
            iconButton("copy", "Copy prompt", () => this.actions.copyPrompt(message)),
            iconButton("trash", "Delete this result", () => this.actions.removeMessage(message))))));
    if (message.fresh) {
      delete message.fresh;
      grid.append(burst());
      setTimeout(() => grid.querySelector(".ic-burst")?.remove(), 1800);
    }
    return node;
  }

  card(entry, index, fresh) {
    const { image, message } = entry;
    const style = styleById(message.config.style);
    const picture = el("img", {
      class: "ic-img", alt: `${message.prompt}${style.id === "none" ? "" : ` (${style.name})`}`, draggable: "false",
      src: artUrl(image.id, artOptions(message, image)),
    });
    const card = el("figure", { class: fresh ? "ic-card is-fresh" : "ic-card" },
      el("button", { type: "button", class: "ic-open", "aria-label": "Open image full size", onclick: () => this.actions.open(entry) }, picture),
      el("figcaption", { class: "ic-tools" },
        iconButton("fit", "Full size", () => this.actions.open(entry)),
        iconButton("download", "Download", () => this.actions.download(entry)),
        iconButton("sparkle", "Variations", () => this.actions.vary(entry)),
        iconButton("trash", "Remove image", () => this.actions.removeImage(entry))));
    card.style.aspectRatio = `${image.width} / ${image.height}`;
    card.style.setProperty("--i", String(index));
    return card;
  }

  /** Mostra o cartão de "gerando" (um quadro por imagem pedida). Devolve o controle para atualizar fase e progresso, ou removê-lo. */
  showPending({ count, width, height }) {
    const status = el("span", { class: "ic-phase" });
    const percent = el("span", { class: "ic-percent" });
    const bar = el("span", { class: "ic-bar-fill" });
    const frames = Array.from({ length: count }, (_, i) => {
      const frame = el("div", { class: "ic-skeleton" }, el("span", { class: "ic-aurora" }), ...twinkles(7));
      frame.style.aspectRatio = `${width} / ${height}`;
      frame.style.setProperty("--i", String(i));
      return frame;
    });
    const grid = el("div", { class: "ic-grid", "data-count": String(count) }, ...frames);
    grid.style.setProperty("--ar", String(width / height));
    const node = el("article", { class: "ic-msg ic-ai ic-pending", "aria-busy": "true" },
      el("span", { class: "ic-avatar is-busy", "aria-hidden": "true" }, icon("sparkle", "icon-sm")),
      el("div", { class: "ic-ai-body" },
        el("p", { class: "ic-working" }, status, percent),
        grid,
        el("div", { class: "ic-bar", "aria-hidden": "true" }, bar)));
    this.pending = {
      node,
      phase: (text) => { status.textContent = `${text}…`; },
      progress: (value) => { bar.style.transform = `scaleX(${value})`; percent.textContent = `${Math.round(value * 100)}%`; },
    };
    this.column.querySelector(".ic-empty")?.remove();
    this.column.append(node);
    this.scrollToEnd();
    return {
      phase: this.pending.phase, progress: this.pending.progress,
      remove: () => { node.remove(); this.pending = null; },
    };
  }
}
