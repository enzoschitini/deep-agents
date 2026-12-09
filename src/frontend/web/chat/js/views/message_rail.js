import { logger } from "../core/log.js";
import { el } from "../ui/dom.js";

const log = logger("message-rail");
const MIN_MESSAGES = 2;
const READING_LINE = 0.35;
const PREVIEW_LENGTH = 280;

/** Un trattino per ogni messaggio dell'utente: il passaggio mostra il testo, il clic chiama `onSelect(nodo)`. */
export class MessageRail {
  constructor({ node, scroller, thread, onSelect }) {
    Object.assign(this, { node, scroller, thread, onSelect });
    this.messages = [];
    this.ticks = [];
    this.queued = false;
    this.list = el("div", { class: "rail-list" });
    this.tip = el("div", { class: "rail-tip", "aria-hidden": "true" });
    this.tip.hidden = true;
    this.node.append(this.list, this.tip);
    this.node.addEventListener("mouseleave", () => this.hidePreview());
    this.list.addEventListener("scroll", () => this.hidePreview(), { passive: true });
    this.scroller.addEventListener("scroll", () => this.queueMark(), { passive: true });
    new MutationObserver(() => this.refresh()).observe(this.thread, { childList: true });
    this.refresh();
  }

  refresh() {
    try {
      this.messages = [...this.thread.querySelectorAll(":scope > .message.user")];
      this.ticks = this.messages.map((message) => this.tick(message));
      this.list.replaceChildren(...this.ticks);
      this.node.hidden = this.messages.length < MIN_MESSAGES;
      this.hidePreview();
      this.queueMark();
    } catch (error) {
      log.error("indice non disegnato", error);
    }
  }

  tick(message) {
    const text = message.dataset.text.trim();
    const preview = text.length > PREVIEW_LENGTH ? `${text.slice(0, PREVIEW_LENGTH - 1)}…` : text;
    const button = el("button", {
      type: "button", class: "rail-tick", "aria-label": `Go to message: ${preview}`,
      onclick: () => this.onSelect(message),
      onmouseenter: () => this.showPreview(button, preview),
      onfocus: () => this.showPreview(button, preview),
      onblur: () => this.hidePreview(),
    });
    return button;
  }

  showPreview(button, preview) {
    this.tip.textContent = preview;
    this.tip.style.top = `${button.offsetTop - this.list.scrollTop + button.offsetHeight / 2}px`;
    this.tip.hidden = false;
  }

  hidePreview() {
    this.tip.hidden = true;
  }

  queueMark() {
    if (this.queued) return;
    this.queued = true;
    requestAnimationFrame(() => this.mark());
  }

  mark() {
    try {
      this.queued = false;
      const current = this.currentIndex();
      this.ticks.forEach((tick, index) => {
        if (index === current) tick.setAttribute("aria-current", "true");
        else tick.removeAttribute("aria-current");
      });
      this.keepVisible(this.ticks[current]);
    } catch (error) {
      log.error("posizione non segnata", error);
    }
  }

  keepVisible(tick) {
    if (!tick) return;
    const { scrollTop, clientHeight } = this.list;
    const bottom = tick.offsetTop + tick.offsetHeight;
    if (tick.offsetTop < scrollTop) this.list.scrollTop = tick.offsetTop;
    else if (bottom > scrollTop + clientHeight) this.list.scrollTop = bottom - clientHeight;
  }

  currentIndex() {
    const { scrollTop, scrollHeight, clientHeight } = this.scroller;
    if (scrollHeight - scrollTop - clientHeight < 2) return this.messages.length - 1;
    const line = this.scroller.getBoundingClientRect().top + clientHeight * READING_LINE;
    const next = this.messages.findIndex((message) => message.getBoundingClientRect().top > line);
    return next === -1 ? this.messages.length - 1 : Math.max(0, next - 1);
  }
}
