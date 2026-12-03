import { el, icon } from "../../js/ui/dom.js";
import { artUrl } from "./art.js";
import { artOptions } from "./simulate.js";
import { modelById, styleById } from "./state.js";

/** Imagem em tela cheia, com setas (← →), Esc para fechar e as ações principais. `items`: `[{ image, message }]`. */
export class Lightbox {
  constructor({ actions }) {
    this.actions = actions;
    this.items = [];
    this.index = 0;
    this.returnTo = null;
    this.picture = el("img", { class: "il-img", alt: "" });
    this.caption = el("p", { class: "il-prompt" });
    this.meta = el("p", { class: "il-meta" });
    this.counter = el("span", { class: "il-counter" });
    this.prev = this.arrow("Previous image", "il-prev", -1);
    this.next = this.arrow("Next image", "il-next", 1);
    this.close = el("button", { type: "button", class: "icon-btn il-close", "aria-label": "Close", title: "Close (Esc)", onclick: () => this.hide() }, icon("x"));
    const button = (name, text, run) => el("button", { type: "button", class: "btn il-btn", onclick: () => run(this.current) }, icon(name, "icon-sm"), el("span", { text }));
    this.node = el("div", { class: "il", role: "dialog", "aria-modal": "true", "aria-label": "Image preview", hidden: true },
      el("div", { class: "il-backdrop", onclick: () => this.hide() }),
      el("div", { class: "il-stage" }, this.picture),
      this.prev, this.next,
      el("div", { class: "il-top" }, this.counter, this.close),
      el("div", { class: "il-foot" },
        el("div", { class: "il-text" }, this.caption, this.meta),
        el("div", { class: "il-actions" },
          button("download", "Download", (entry) => actions.download(entry)),
          button("retry", "Variations", (entry) => { this.hide(); actions.vary(entry); }),
          button("sliders", "Reuse settings", (entry) => { this.hide(); actions.reuse(entry); }))));
    this.node.addEventListener("keydown", (event) => this.onKey(event));
  }

  get current() {
    return this.items[this.index];
  }

  arrow(label, className, step) {
    return el("button", { type: "button", class: `il-arrow ${className}`, "aria-label": label, title: label, onclick: () => this.go(this.index + step) }, icon("chevron"));
  }

  show(items, imageId) {
    this.items = items;
    this.index = Math.max(0, items.findIndex((entry) => entry.image.id === imageId));
    this.returnTo = document.activeElement;
    this.node.hidden = false;
    this.draw();
    this.close.focus({ preventScroll: true });
  }

  hide() {
    if (this.node.hidden) return;
    this.node.hidden = true;
    this.picture.removeAttribute("src");
    this.returnTo?.focus?.({ preventScroll: true });
  }

  go(target) {
    const count = this.items.length;
    if (count < 2) return;
    this.index = (target + count) % count;
    this.draw();
  }

  draw() {
    const entry = this.current;
    if (!entry) return this.hide();
    const { image, message } = entry;
    this.picture.src = artUrl(image.id, artOptions(message, image));
    this.picture.alt = message.prompt;
    this.picture.style.aspectRatio = `${image.width} / ${image.height}`;
    this.caption.textContent = message.prompt;
    const style = styleById(message.config.style);
    this.meta.textContent = [`${image.width} × ${image.height}`, modelById(message.config.model).name, style.id === "none" ? null : style.name, `seed ${image.seed}`].filter(Boolean).join(" · ");
    this.counter.textContent = `${this.index + 1} / ${this.items.length}`;
    this.prev.hidden = this.next.hidden = this.items.length < 2;
  }

  onKey(event) {
    if (event.key === "Escape") this.hide();
    else if (event.key === "ArrowLeft") this.go(this.index - 1);
    else if (event.key === "ArrowRight") this.go(this.index + 1);
    else if (event.key === "Tab") {
      const focusable = [...this.node.querySelectorAll("button:not([hidden])")];
      const first = focusable[0];
      const last = focusable.at(-1);
      if (event.shiftKey && document.activeElement === first) { last.focus(); event.preventDefault(); }
      else if (!event.shiftKey && document.activeElement === last) { first.focus(); event.preventDefault(); }
      return;
    } else return;
    event.preventDefault();
    event.stopPropagation();
  }
}
