import { logger } from "../core/log.js";
import { el, icon } from "./dom.js";

const log = logger("menu");
const GAP = 4;
const MARGIN = 8;

/** Menu a comparsa unico. Riceve il suo nodo; `open` accetta un'ancora (elemento o punto) e le voci. */
export class Menu {
  constructor(node) {
    this.node = node;
    this.anchor = null;
    this.onClose = null;
    document.addEventListener("pointerdown", (event) => {
      if (!this.node.hidden && !this.node.contains(event.target) && !this.anchor?.contains?.(event.target)) this.close();
    });
    document.addEventListener("keydown", (event) => this.onKey(event));
    window.addEventListener("resize", () => this.close());
  }

  open(anchor, items, { onClose } = {}) {
    try {
      if (!this.node.hidden && this.anchor === anchor) return this.close();
      this.close();
      this.anchor = anchor;
      this.onClose = onClose;
      this.node.replaceChildren(...items.map((item) => this.build(item)));
      this.node.hidden = false;
      anchor.setAttribute?.("aria-expanded", "true");
      this.place(anchor);
      this.node.querySelector("button")?.focus({ preventScroll: true });
    } catch (error) {
      log.error("menu non aperto", error);
    }
  }

  build(item) {
    if (item.separator) return el("hr");
    if (item.title) return el("div", { class: "menu-title", text: item.title });
    const checkable = item.checked !== undefined;
    const button = el("button", {
      type: "button", class: item.danger ? "menu-item danger" : "menu-item",
      role: checkable ? "menuitemcheckbox" : "menuitem", "aria-checked": checkable ? String(item.checked) : undefined,
    },
    item.icon && icon(item.icon),
    el("span", { class: "menu-item-text" }, el("span", { text: item.label }),
      item.hint && el("span", { class: "menu-item-hint", text: item.hint })),
    item.checked && icon("check", "menu-check"));
    button.addEventListener("click", () => {
      this.close();
      item.onSelect?.();
    });
    return button;
  }

  place(anchor) {
    const rect = anchor.getBoundingClientRect?.() ?? { left: anchor.x, right: anchor.x, top: anchor.y, bottom: anchor.y };
    this.node.style.left = "0px";
    this.node.style.top = "0px";
    const width = this.node.offsetWidth;
    const height = this.node.offsetHeight;
    const alignRight = rect.left + width > innerWidth - MARGIN;
    const left = alignRight ? rect.right - width : rect.left;
    const below = rect.bottom + GAP + height <= innerHeight - MARGIN;
    const top = below ? rect.bottom + GAP : rect.top - GAP - height;
    this.node.style.left = `${Math.max(MARGIN, Math.min(left, innerWidth - width - MARGIN))}px`;
    this.node.style.top = `${Math.max(MARGIN, Math.min(top, innerHeight - height - MARGIN))}px`;
  }

  onKey(event) {
    if (this.node.hidden) return;
    if (event.key === "Escape") {
      event.preventDefault();
      const anchor = this.anchor;
      this.close();
      anchor?.focus?.();
      return;
    }
    if (event.key === "Tab") return this.close();
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    event.preventDefault();
    const buttons = [...this.node.querySelectorAll("button")];
    const step = event.key === "ArrowDown" ? 1 : -1;
    const next = (buttons.indexOf(document.activeElement) + step + buttons.length) % buttons.length;
    buttons[next]?.focus();
  }

  close() {
    if (this.node.hidden) return;
    this.node.hidden = true;
    this.anchor?.setAttribute?.("aria-expanded", "false");
    this.anchor = null;
    this.onClose?.();
    this.onClose = null;
  }
}
