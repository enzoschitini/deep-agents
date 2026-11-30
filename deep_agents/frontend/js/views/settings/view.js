import { logger } from "../../core/log.js";
import { byId, el, icon, iconButton } from "../../ui/dom.js";
import { AppearanceSection } from "./appearance.js";
import { DataSection } from "./data.js";
import { GeneralSection } from "./general.js";
import { UsageSection } from "./usage.js";

const log = logger("settings");

export const SECTIONS = [
  { id: "generale", name: "Generale", icon: "user", type: GeneralSection },
  { id: "aspetto", name: "Aspetto", icon: "palette", type: AppearanceSection },
  { id: "utilizzo", name: "Utilizzo", icon: "chart", type: UsageSection },
  { id: "dati", name: "Dati", icon: "database", type: DataSection },
];

/** Pagina delle impostazioni: menu delle sezioni e contenuto. `context` passa dipendenze e azioni alle sezioni. */
export class SettingsView {
  constructor({ context, onSelect, onClose }) {
    Object.assign(this, { context, onSelect, onClose });
    this.main = byId("main");
    this.node = byId("settings");
    this.section = null;
    this.current = null;
  }

  get isOpen() {
    return this.current !== null;
  }

  open(id) {
    try {
      const entry = SECTIONS.find((item) => item.id === id) ?? SECTIONS[0];
      if (this.current === entry.id) return;
      this.current = entry.id;
      this.section = new entry.type(this.context);
      const body = el("div", { class: "set-body" });
      const nav = el("nav", { class: "set-nav", "aria-label": "Sezioni delle impostazioni" },
        ...SECTIONS.map((item) => el("button", {
          type: "button", class: "set-tab", "data-section": item.id, "aria-current": item.id === entry.id ? "page" : undefined,
          onclick: () => this.onSelect(item.id),
        }, icon(item.icon), el("span", { text: item.name }))));
      this.node.replaceChildren(el("div", { class: "set-page" },
        el("header", { class: "set-header" }, el("h1", { text: "Impostazioni" }),
          iconButton("x", "Chiudi le impostazioni", "icon-btn set-close", () => this.onClose())),
        el("div", { class: "set-layout" }, nav,
          el("div", { class: "set-content" }, el("h2", { class: "set-title", text: entry.name }), body))));
      this.main.dataset.panel = "settings";
      this.node.hidden = false;
      this.section.render(body);
      this.node.scrollTop = 0;
    } catch (error) {
      log.error("impostazioni non aperte", id, error);
    }
  }

  close() {
    if (!this.isOpen) return;
    this.current = this.section = null;
    delete this.main.dataset.panel;
    this.node.hidden = true;
    this.node.replaceChildren();
  }

  profileChanged() {
    this.section?.profileChanged?.();
  }

  update(state, busy) {
    try {
      this.section?.update?.(state, busy);
    } catch (error) {
      log.error("sezione non aggiornata", error);
    }
  }
}
