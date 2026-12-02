import { el, icon } from "../../js/ui/dom.js";
import { logger } from "../../js/core/log.js";
import { appIcon } from "../../js/views/app_icon.js";
import { Board } from "./board.js";
import { OutputDock } from "./output.js";
import { Panel } from "./panel.js";
import { runParser } from "./client.js";
import { DraftStore } from "./state.js";
import { buildPalette, buildZoomBar } from "./toolbar.js";

const log = logger("parser:workspace");
const SAVE_DELAY = 300;

/** Tela de execução do Parser: quadro do esquema ao centro, configurações à direita. O parser roda no backend, pelo `service` que a vista entrega. */
export default class ParserWorkspace {
  constructor({ id = "parser", name = "Parser", service, onBack, menuButton, notify }) {
    Object.assign(this, { id, name, service, onBack, menuButton, notify });
    this.draft = new DraftStore();
    this.running = false;
    this.saveTimer = null;
    this.build();
  }

  build() {
    const { schema } = this.draft;
    this.board = new Board({
      model: schema, onNotice: (text) => this.notify(text),
      onSelect: (id) => this.panel.setSelected(id),
    });
    this.panel = new Panel({ draft: this.draft, onNotice: (text) => this.notify(text), onChange: () => this.scheduleSave() });
    this.dock = new OutputDock({ schema, onNotice: (text) => this.notify(text) });
    this.unsubscribe = schema.subscribe((change) => {
      this.scheduleSave();
      this.dock.refresh();
      if (change !== "move") this.panel.refreshNode();
    });
    this.run = el("button", { type: "button", class: "btn btn-primary pw-run", onclick: () => this.execute() }, icon("play", "icon-sm"), el("span", { text: "Esegui" }));
    this.schemaBtn = el("button", { type: "button", class: "btn pw-ghost", title: "Mostra il JSON Schema", onclick: () => this.dock.toggleSchema() }, icon("braces", "icon-sm"), el("span", { text: "Schema" }));
    this.panelBtn = el("button", { type: "button", class: "icon-btn pw-panel-btn", title: "Configurazione", "aria-label": "Configurazione", onclick: () => this.node.classList.toggle("is-panel-open") }, icon("panel"));
    this.node = el("div", { class: "pw" },
      el("header", { class: "pw-top" },
        this.menuButton(),
        el("button", { type: "button", class: "pw-back", "aria-label": "Torna all'applicazione", title: "Torna all'applicazione", onclick: () => this.onBack() }, icon("chevron", "icon-sm pw-back-icon")),
        el("span", { class: "pw-badge" }, appIcon(this.id, this.name)),
        el("div", { class: "pw-title" },
          el("span", { class: "pw-name", text: this.name }),
          el("span", { class: "pw-sub", text: "Usa il modello scelto · le chiamate hanno un costo" })),
        el("span", { class: "pw-spacer" }),
        el("button", { type: "button", class: "btn pw-ghost", text: "Ripristina", title: "Torna all'esempio iniziale", onclick: () => this.resetAll() }),
        this.schemaBtn, this.panelBtn, this.run),
      el("div", { class: "pw-main" },
        el("div", { class: "pw-stage" }, this.board.node, buildPalette(this.board), buildZoomBar(this.board, schema), this.dock.node),
        this.panel.node));
  }

  mount(parent) {
    parent.replaceChildren(this.node);
    this.loadOptions();
  }

  async loadOptions() {
    try {
      const options = await this.service.options();
      this.draft.setModels(options.models, options.default_model);
      this.panel.draw();
    } catch (error) {
      log.error("opções do parser não carregadas", error);
      this.notify("Elenco dei modelli non caricato: uso quello predefinito.");
    }
  }

  destroy() {
    clearTimeout(this.saveTimer);
    this.draft.save();
    this.unsubscribe();
    this.board.destroy();
  }

  scheduleSave() {
    clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => this.draft.save(), SAVE_DELAY);
  }

  resetAll() {
    this.draft.reset();
    this.board.select(null);
    this.board.render();
    this.board.fit();
    this.dock.result = null;
    this.dock.close();
    this.panel.show("testo");
    this.notify("Esempio iniziale ripristinato.");
  }

  async execute() {
    if (this.running) return;
    const { config, schema } = this.draft;
    if (!config.text.trim()) {
      this.panel.show("testo");
      this.node.classList.add("is-panel-open");
      this.notify("Scrivi o carica un testo da analizzare.");
      return;
    }
    const problem = schema.root && schema.children(schema.root.id).length ? schema.problem() : "Aggiungi almeno un campo allo schema.";
    if (problem) {
      this.notify(problem);
      return;
    }
    this.running = true;
    this.run.disabled = true;
    this.run.lastChild.textContent = "In esecuzione…";
    this.dock.start();
    try {
      this.dock.finish(await runParser(this.service, this.draft));
    } catch (error) {
      log.error("execução falhou", error);
      this.dock.fail(error.message || "Esecuzione non riuscita.");
    } finally {
      this.running = false;
      this.run.disabled = false;
      this.run.lastChild.textContent = "Esegui";
    }
  }
}
