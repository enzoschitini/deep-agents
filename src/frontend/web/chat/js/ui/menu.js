import { logger } from "../core/log.js";
import { el, icon } from "./dom.js";

const log = logger("menu");
const GAP = 4;
const MARGIN = 8;

/** Menu a comparsa unico. Riceve il suo nodo; `open` accetta un'ancora (elemento o punto) e le voci.
 *  Una voce con `submenu` apre un riquadro di lato; una voce con `switched` è un interruttore e non chiude. */
export class Menu {
  constructor(node) {
    this.node = node;
    this.anchor = null;
    this.onClose = null;
    this.sub = null;
    this.subAnchor = null;
    document.addEventListener("pointerdown", (event) => {
      const inside = this.node.contains(event.target) || this.sub?.contains(event.target);
      if (!this.node.hidden && !inside && !this.anchor?.contains?.(event.target)) this.close();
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
    const switched = item.switched !== undefined;
    const checkable = switched || item.checked !== undefined;
    const hint = el("span", { class: "menu-item-hint" });
    const refresh = () => {
      hint.textContent = (typeof item.hint === "function" ? item.hint() : item.hint) || "";
      hint.hidden = !hint.textContent;
    };
    const button = el("button", {
      type: "button", class: item.danger ? "menu-item danger" : "menu-item",
      role: checkable ? "menuitemcheckbox" : "menuitem",
      "aria-checked": checkable ? String(switched ? item.switched : item.checked) : undefined,
      "aria-haspopup": item.submenu ? "menu" : undefined, "aria-expanded": item.submenu ? "false" : undefined,
    },
    item.icon && icon(item.icon),
    el("span", { class: "menu-item-text" }, el("span", { text: item.label }), hint),
    item.checked && icon("check", "menu-check"),
    switched && el("span", { class: "switch", "aria-hidden": "true" }, el("span", { class: "switch-track" })),
    item.submenu && icon("chevron", "menu-chevron"));
    refresh();
    button.refresh = refresh;
    button.addEventListener("click", () => {
      if (item.submenu) return this.toggleSubmenu(button, item.submenu);
      if (switched) {
        button.setAttribute("aria-checked", String(button.getAttribute("aria-checked") !== "true"));
        item.onSelect?.();
        return this.subAnchor?.refresh();
      }
      this.close();
      item.onSelect?.();
    });
    return button;
  }

  toggleSubmenu(row, items) {
    try {
      if (this.subAnchor === row) return this.closeSubmenu();
      this.closeSubmenu();
      this.sub ??= document.body.appendChild(el("div", { class: "menu submenu", role: "menu", hidden: true }));
      this.sub.replaceChildren(...items().map((item) => this.build(item)));
      this.sub.hidden = false;
      this.subAnchor = row;
      row.setAttribute("aria-expanded", "true");
      this.placeBeside(row);
      this.sub.querySelector("button")?.focus({ preventScroll: true });
    } catch (error) {
      log.error("sottomenu non aperto", error);
    }
  }

  /** A destra del menu; se non ci sta, a sinistra; su schermi stretti, sopra il menu. */
  placeBeside(row) {
    const menu = this.node.getBoundingClientRect();
    this.sub.style.left = "0px";
    this.sub.style.top = "0px";
    const width = this.sub.offsetWidth;
    const height = this.sub.offsetHeight;
    let left = menu.right + GAP;
    if (left + width > innerWidth - MARGIN) left = menu.left - GAP - width;
    if (left < MARGIN) left = innerWidth - width - MARGIN;
    const top = Math.min(row.getBoundingClientRect().top - 6, innerHeight - height - MARGIN);
    this.sub.style.left = `${Math.max(MARGIN, left)}px`;
    this.sub.style.top = `${Math.max(MARGIN, top)}px`;
  }

  closeSubmenu() {
    if (!this.subAnchor) return;
    this.sub.hidden = true;
    this.subAnchor.setAttribute("aria-expanded", "false");
    this.subAnchor = null;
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
    const focused = document.activeElement;
    const inSubmenu = Boolean(this.sub?.contains(focused));
    if (this.subAnchor && (event.key === "Escape" || (event.key === "ArrowLeft" && inSubmenu))) {
      event.preventDefault();
      const row = this.subAnchor;
      this.closeSubmenu();
      return row.focus();
    }
    if (event.key === "ArrowRight" && !inSubmenu && focused?.getAttribute("aria-haspopup") && focused !== this.subAnchor) {
      event.preventDefault();
      return focused.click();
    }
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
    const buttons = [...(inSubmenu ? this.sub : this.node).querySelectorAll("button")];
    const step = event.key === "ArrowDown" ? 1 : -1;
    const next = (buttons.indexOf(document.activeElement) + step + buttons.length) % buttons.length;
    buttons[next]?.focus();
  }

  close() {
    if (this.node.hidden) return;
    this.closeSubmenu();
    this.node.hidden = true;
    this.anchor?.setAttribute?.("aria-expanded", "false");
    this.anchor = null;
    this.onClose?.();
    this.onClose = null;
  }
}
