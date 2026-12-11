import { logger } from "../core/log.js";
import { byId, el, icon } from "../ui/dom.js";
import { appColor, appIcon } from "./app_icon.js";
import { isPreview, loadShowcase, loadWorkspace } from "../../apps/registry.js";
import { Carousel } from "./carousel.js";

const log = logger("applications");

const TITLE = "Applications";
const KIND = "Application";
const AUTHOR = "Alighiero";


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
    if (this.main.dataset.panel === "applications") delete this.main.dataset.panel;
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
    this.node.replaceChildren(el("div", { class: "apps-loading", text: "Opening…" }));
    const Workspace = await loadWorkspace(item.id);
    if (ticket !== this.ticket) return;
    if (!Workspace) {
      delete this.node.dataset.mode;
      this.node.replaceChildren(el("div", { class: "apps-page" }, this.notice("Screen unavailable", "This application does not have a run screen yet.", true)));
      return;
    }
    this.workspace = new Workspace({
      id: item.id, name: item.name, service: this.serviceFor(item.id), menuButton: () => this.menuButton(),
      onBack: () => this.onOpen(item.id), notify: (text) => this.onNotice(text),
    });
    this.workspace.mount(this.node);
    if (isPreview(item.id)) {
      this.node.append(el("div", { class: "app-preview-pill", role: "note" }, icon("info", "icon-sm"),
        el("span", { text: "Preview: this screen is a simulation, nothing is processed yet." })));
    }
  }

  previewBadge(item) {
    return isPreview(item.id) ? el("span", { class: "app-preview-tag", text: "Coming soon" }) : null;
  }

  previewNotice() {
    return el("div", { class: "app-preview-note", role: "note" },
      el("span", { class: "app-preview-note-icon" }, icon("info")),
      el("div", {},
        el("strong", { text: "Preview" }),
        el("p", { text: "This application is coming soon. You can try the screen, but it is a simulation: nothing is processed yet." })));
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
      if (this.catalog === null) page = this.notice("Applications unavailable", "Couldn't load the list: try reloading the page.");
      else if (!this.current) page = this.list();
      else if (found) page = this.detail(found);
      else page = this.notice("Application not found", "This application does not exist.", true);
      this.node.replaceChildren(el("div", { class: "apps-page" }, page));
    } catch (error) {
      log.error("pagina delle applicazioni non disegnata", this.current, error);
    }
  }

  menuButton() {
    return el("button", {
      type: "button", class: "icon-btn only-narrow", "aria-label": "Show sidebar", title: "Show sidebar",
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
      type: "search", class: "apps-search-input", placeholder: "Search applications", "aria-label": "Search applications",
      oninput: (event) => fill(event.target.value),
    });
    fill("");
    const count = this.catalog.length;
    return el("div", {},
      el("header", { class: "apps-header" }, this.menuButton(), el("h1", { text: TITLE })),
      el("p", { class: "apps-lede", text: "Focused tools for one job each. They run on this computer, with a single model call and no agent loop." }),
      el("div", { class: "apps-toolbar" },
        el("label", { class: "apps-search" }, icon("search", "icon-sm"), search),
        el("span", { class: "apps-chip" }, icon("apps", "icon-sm"), el("span", { text: count === 1 ? "1 app" : `${count} apps` }))),
      results);
  }

  sections(items, needle) {
    if (!items.length) {
      return [el("div", { class: "apps-empty" },
        el("span", { class: "apps-empty-icon" }, icon(needle ? "search" : "apps")),
        el("h2", { text: needle ? "Nothing matches your search" : "No applications yet" }),
        el("p", { text: needle ? "Try another word, or clear the search to see every application." : "Applications added to the catalog show up here." }))];
    }
    return [el("section", { class: "apps-section" },
      el("h2", { class: "apps-section-title", text: needle ? "Results" : "Your applications" }),
      el("div", { class: "apps-grid" }, ...items.map((item) => this.row(item))))];
  }

  row(item) {
    const card = el("article", { class: "app-card" },
      el("div", { class: "app-card-cover" },
        el("span", { class: "app-badge app-card-badge", "aria-hidden": "true" }, appIcon(item.id, item.name)),
        this.previewBadge(item)),
      el("div", { class: "app-card-body" },
        el("h3", { class: "app-card-name" },
          el("button", { type: "button", class: "app-card-open", text: item.name, onclick: () => this.onOpen(item.id) })),
        el("p", { class: "app-card-summary", text: item.summary })),
      el("div", { class: "app-card-foot" },
        el("span", { class: "app-card-meta", text: `${KIND} by ${AUTHOR}` }),
        el("button", {
          type: "button", class: "app-card-run", "aria-label": `Run ${item.name}`,
          onclick: (event) => { event.stopPropagation(); this.onRun(item.id); },
        }, icon("play", "icon-sm"), el("span", { text: "Run" }))));
    card.style.setProperty("--app-color", appColor(item.id, item.name));
    card.addEventListener("click", () => this.onOpen(item.id));
    return card;
  }

  fact(label, ...value) {
    return el("div", { class: "app-fact" }, el("dt", { text: label }), el("dd", {}, ...value));
  }

  meta(label, ...value) {
    return el("div", { class: "app-meta" }, el("span", { class: "app-meta-label", text: label }), ...value);
  }

  /** Preenche, sem bloquear a página, o carrossel (entre o texto e "Details") e os blocos depois de "Details". */
  async fillShowcase(id, top, more) {
    const showcase = await loadShowcase(id);
    if (!showcase || !top.isConnected) return;
    try {
      top.replaceChildren(new Carousel({ slides: showcase.slides, label: "Screens" }).node);
      more.replaceChildren(...showcase.sections.flatMap(({ title, build }) => [el("h2", { class: "app-block-title app-block-gap", text: title }), build()]));
    } catch (error) {
      log.error("vitrine não desenhada", id, error);
    }
  }

  detail(item) {
    const top = el("div", { class: "app-showcase" });
    const more = el("div", { class: "app-more" });
    this.fillShowcase(item.id, top, more);
    return el("div", {},
      el("header", { class: "apps-header" }, this.menuButton(), this.backLink()),
      el("div", { class: "app-hero" },
        el("span", { class: "app-badge app-badge-lg" }, appIcon(item.id, item.name)),
        el("div", { class: "app-hero-text" },
          el("h1", { text: item.name }),
          el("p", { class: "app-summary", text: `By ${AUTHOR} · ${item.summary}` })),
        el("button", { type: "button", class: "btn btn-primary app-run", text: "Run", onclick: () => this.onRun(item.id) })),
      isPreview(item.id) && this.previewNotice(),
      el("div", { class: "app-body" },
        el("div", { class: "app-main" },
          ...item.description.split("\n\n").map((text) => el("p", { class: "app-description", text })),
          top,
          el("h2", { class: "app-block-title", text: "Details" }),
          el("dl", { class: "app-card-box" },
            this.fact("Identifier", el("code", { text: item.id })),
            this.fact("Type", KIND),
            this.fact("Execution", "A single model call for a specific task, with no agent loop")),
          more),
        el("aside", { class: "app-side" },
          this.meta("Developer", el("span", { text: AUTHOR })),
          this.meta("Execution", el("span", { text: "Local, on this computer" })),
          this.meta("Categories", el("span", { class: "app-tags" },
            el("span", { class: "app-tag", text: KIND }), el("span", { class: "app-tag", text: "Model" }))))));
  }

  notice(title, text, withBack = false) {
    return el("div", {},
      el("header", { class: "apps-header" }, this.menuButton(), withBack ? this.backLink() : el("h1", { text: TITLE })),
      el("div", { class: "apps-notice" },
        el("span", { class: "apps-empty-icon" }, icon("info")),
        el("h2", { text: title }), el("p", { text })));
  }
}
