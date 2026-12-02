import { logger } from "../core/log.js";
import { byId, el, icon } from "../ui/dom.js";
import { appIcon } from "./app_icon.js";
import { loadWorkspace } from "../../apps/registry.js";

const log = logger("applications");

const TITLE = "Applicazioni";
const KIND = "Applicazione";
const AUTHOR = "Deep Agents";


/** Pagina delle applicazioni: elenco, scheda di una applicazione e avvisi. `onOpen(id)` cambia l'indirizzo: lo fa l'App. */
export class ApplicationsView {
  constructor({ onOpen, onRun, onMenu, onNotice, serviceFor }) {
    Object.assign(this, { onOpen, onRun, onMenu, onNotice, serviceFor });
    this.main = byId("main");
    this.node = byId("apps");
    this.catalog = null;
    this.current = null;
    this.running = false;
    this.workspace = null;
    this.ticket = 0;
  }

  get isOpen() {
    return this.current !== null;
  }

  setCatalog(items) {
    this.catalog = Array.isArray(items) ? items : null;
    if (this.isOpen) this.draw();
  }

  open(id = "", run = false) {
    const same = this.current === id && this.running === run;
    this.current = id;
    this.running = run;
    this.main.dataset.panel = "applications";
    this.node.hidden = false;
    if (same && this.workspace) return;
    this.draw();
    this.node.scrollTop = 0;
  }

  close() {
    if (!this.isOpen) return;
    this.current = null;
    this.running = false;
    this.leaveWorkspace();
    delete this.main.dataset.panel;
    this.node.hidden = true;
    this.node.replaceChildren();
  }

  leaveWorkspace() {
    this.ticket += 1;
    this.workspace?.destroy();
    this.workspace = null;
    delete this.node.dataset.mode;
  }

  async drawWorkspace(item) {
    const ticket = ++this.ticket;
    this.workspace?.destroy();
    this.workspace = null;
    this.node.dataset.mode = "workspace";
    this.node.replaceChildren(el("div", { class: "apps-loading", text: "Apertura…" }));
    const Workspace = await loadWorkspace(item.id);
    if (ticket !== this.ticket) return;
    if (!Workspace) {
      delete this.node.dataset.mode;
      this.node.replaceChildren(el("div", { class: "apps-page" }, this.notice("Schermata non disponibile", "Questa applicazione non ha ancora una schermata di esecuzione.", true)));
      return;
    }
    this.workspace = new Workspace({
      id: item.id, name: item.name, service: this.serviceFor(item.id), menuButton: () => this.menuButton(),
      onBack: () => this.onOpen(item.id), notify: (text) => this.onNotice(text),
    });
    this.workspace.mount(this.node);
  }

  draw() {
    try {
      const found = this.catalog?.find((item) => item.id === this.current);
      if (this.running && found) {
        this.drawWorkspace(found);
        return;
      }
      this.leaveWorkspace();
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
    const results = el("div", { class: "apps-results" });
    const fill = (query) => {
      const needle = query.trim().toLowerCase();
      const shown = this.catalog.filter((item) => `${item.name} ${item.summary}`.toLowerCase().includes(needle));
      results.replaceChildren(...this.sections(shown, needle));
    };
    const search = el("input", {
      type: "search", class: "apps-search-input", placeholder: "Cerca", "aria-label": "Cerca applicazioni",
      oninput: (event) => fill(event.target.value),
    });
    fill("");
    return el("div", {},
      el("header", { class: "apps-header" }, this.menuButton(), el("h1", { text: TITLE })),
      el("div", { class: "apps-toolbar" },
        el("label", { class: "apps-search" }, icon("search", "icon-sm"), search),
        el("span", { class: "apps-chip", text: "Tutto" })),
      results);
  }

  sections(items, needle) {
    if (!items.length) return [el("p", { class: "apps-empty", text: needle ? "Nessun risultato" : "Nessuna applicazione" })];
    return [el("section", { class: "apps-section" },
      el("h2", { class: "apps-section-title", text: needle ? "Risultati" : "Le tue applicazioni" }),
      el("div", { class: "apps-list" }, ...items.map((item) => this.row(item))))];
  }

  row(item) {
    return el("button", { type: "button", class: "app-row", onclick: () => this.onOpen(item.id) },
      el("span", { class: "app-badge" }, appIcon(item.id, item.name)),
      el("span", { class: "app-row-body" },
        el("span", { class: "app-row-name", text: item.name }),
        el("span", { class: "app-row-summary", text: item.summary }),
        el("span", { class: "app-row-meta", text: `${KIND} · ${AUTHOR}` })));
  }

  fact(label, ...value) {
    return el("div", { class: "app-fact" }, el("dt", { text: label }), el("dd", {}, ...value));
  }

  meta(label, ...value) {
    return el("div", { class: "app-meta" }, el("span", { class: "app-meta-label", text: label }), ...value);
  }

  detail(item) {
    return el("div", {},
      el("header", { class: "apps-header" }, this.menuButton(), this.backLink()),
      el("div", { class: "app-hero" },
        el("span", { class: "app-badge app-badge-lg" }, appIcon(item.id, item.name)),
        el("div", { class: "app-hero-text" },
          el("h1", { text: item.name }),
          el("p", { class: "app-summary", text: `Di ${AUTHOR} · ${item.summary}` })),
        el("button", { type: "button", class: "btn btn-primary app-run", text: "Esegui", onclick: () => this.onRun(item.id) })),
      el("div", { class: "app-body" },
        el("div", { class: "app-main" },
          el("p", { class: "app-description", text: item.description }),
          el("h2", { class: "app-block-title", text: "Dettagli" }),
          el("dl", { class: "app-card-box" },
            this.fact("Identificativo", el("code", { text: item.id })),
            this.fact("Tipo", KIND),
            this.fact("Esecuzione", "Una chiamata al modello per un compito preciso, senza un ciclo di agenti"))),
        el("aside", { class: "app-side" },
          this.meta("Sviluppatore", el("span", { text: AUTHOR })),
          this.meta("Esecuzione", el("span", { text: "In locale, su questo computer" })),
          this.meta("Categorie", el("span", { class: "app-tags" },
            el("span", { class: "app-tag", text: KIND }), el("span", { class: "app-tag", text: "Modello" }))))));
  }

  notice(title, text, withBack = false) {
    return el("div", {},
      el("header", { class: "apps-header" }, this.menuButton(), withBack ? this.backLink() : el("h1", { text: TITLE })),
      el("div", { class: "apps-notice" }, el("h2", { text: title }), el("p", { text })));
  }
}
