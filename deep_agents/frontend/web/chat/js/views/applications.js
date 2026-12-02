import { logger } from "../core/log.js";
import { byId, el, icon } from "../ui/dom.js";

const log = logger("applications");

const INTRO = "Programmi che usano un modello per un compito preciso, senza un ciclo di agenti.";
const TITLE = "Applicazioni";

const initial = (name) => (name || "?").slice(0, 1).toUpperCase();

/** Pagina delle applicazioni: elenco, scheda di una applicazione e avvisi. `onOpen(id)` cambia l'indirizzo: lo fa l'App. */
export class ApplicationsView {
  constructor({ onOpen, onMenu }) {
    Object.assign(this, { onOpen, onMenu });
    this.main = byId("main");
    this.node = byId("apps");
    this.catalog = null;
    this.current = null;
  }

  get isOpen() {
    return this.current !== null;
  }

  setCatalog(items) {
    this.catalog = Array.isArray(items) ? items : null;
    if (this.isOpen) this.draw();
  }

  open(id = "") {
    this.current = id;
    this.main.dataset.panel = "applications";
    this.node.hidden = false;
    this.draw();
    this.node.scrollTop = 0;
  }

  close() {
    if (!this.isOpen) return;
    this.current = null;
    delete this.main.dataset.panel;
    this.node.hidden = true;
    this.node.replaceChildren();
  }

  draw() {
    try {
      const found = this.catalog?.find((item) => item.id === this.current);
      let page;
      if (this.catalog === null) page = this.notice("Applicazioni non disponibili", "Impossibile caricare l'elenco: riprova ricaricando la pagina.");
      else if (!this.current) page = this.list();
      else if (found) page = this.detail(found);
      else page = this.notice("Applicazione non trovata", "Questa applicazione non esiste.", true);
      this.node.replaceChildren(el("div", { class: "apps-page" }, page));
    } catch (error) {
      log.error("pagina delle applicazioni non disegnata", this.current, error);
    }
  }

  menuButton() {
    return el("button", {
      type: "button", class: "icon-btn only-narrow", "aria-label": "Mostra barra laterale", title: "Mostra barra laterale",
      onclick: () => this.onMenu(),
    }, icon("panel"));
  }

  backLink() {
    return el("button", { type: "button", class: "apps-back", onclick: () => this.onOpen("") },
      icon("chevron", "icon-sm apps-back-icon"), el("span", { text: TITLE }));
  }

  list() {
    const body = this.catalog.length
      ? el("div", { class: "apps-grid" }, ...this.catalog.map((item) => this.card(item)))
      : el("p", { class: "apps-empty", text: "Nessuna applicazione" });
    return el("div", {},
      el("header", { class: "apps-header" }, this.menuButton(), el("h1", { text: TITLE })),
      el("p", { class: "apps-intro", text: INTRO }),
      body);
  }

  card(item) {
    return el("button", { type: "button", class: "app-card", onclick: () => this.onOpen(item.id) },
      el("span", { class: "app-badge", "aria-hidden": "true", text: initial(item.name) }),
      el("span", { class: "app-card-text" },
        el("span", { class: "app-card-name", text: item.name }),
        el("span", { class: "app-card-summary", text: item.summary })));
  }

  detail(item) {
    return el("div", {},
      el("header", { class: "apps-header" }, this.menuButton(), this.backLink()),
      el("div", { class: "app-hero" },
        el("span", { class: "app-badge app-badge-lg", "aria-hidden": "true", text: initial(item.name) }),
        el("div", {}, el("h1", { text: item.name }), el("p", { class: "app-summary", text: item.summary }))),
      el("section", { class: "app-section" },
        el("h2", { text: "Cosa fa" }),
        el("p", { class: "app-description", text: item.description })),
      el("div", { class: "app-actions" },
        el("button", { type: "button", class: "btn btn-primary app-run", text: "Esegui" })));
  }

  notice(title, text, withBack = false) {
    return el("div", {},
      el("header", { class: "apps-header" }, this.menuButton(), withBack ? this.backLink() : el("h1", { text: TITLE })),
      el("div", { class: "apps-notice" }, el("h2", { text: title }), el("p", { text })));
  }
}
