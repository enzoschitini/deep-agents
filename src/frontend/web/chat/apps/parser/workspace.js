import { el, icon } from "../../js/ui/dom.js";
import { Menu } from "../../js/ui/menu.js";
import { logger } from "../../js/core/log.js";
import { appIcon } from "../../js/views/app_icon.js";
import { Board } from "./board.js";
import { OutputDock } from "./output.js";
import { Panel } from "./panel.js";
import { runParser } from "./client.js";
import { DraftStore } from "./state.js";
import { buildPalette, buildZoomBar } from "./toolbar.js";
import { TEMPLATES, templateById } from "./templates.js";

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
    this.run = el("button", { type: "button", class: "btn btn-primary pw-run", onclick: () => this.execute() }, icon("play", "icon-sm"), el("span", { text: "Run" }));
    this.schemaBtn = el("button", { type: "button", class: "btn pw-ghost", title: "Show the JSON Schema", onclick: () => this.dock.toggleSchema() }, icon("braces", "icon-sm"), el("span", { class: "pw-label", text: "Schema" }));
    this.templatesBtn = el("button", { type: "button", class: "btn pw-ghost", title: "Load a ready-made example", "aria-haspopup": "menu", onclick: () => this.openTemplates() },
      icon("list", "icon-sm pw-icon-narrow"), el("span", { class: "pw-label", text: "Templates" }), icon("chevron", "icon-sm pw-chevron"));
    this.templatesMenu = new Menu(document.body.appendChild(el("div", { class: "menu", role: "menu", hidden: true })));
    this.panelBtn = el("button", { type: "button", class: "icon-btn pw-panel-btn", title: "Configuration", "aria-label": "Configuration", onclick: () => this.node.classList.toggle("is-panel-open") }, icon("panel"));
    this.node = el("div", { class: "pw" },
      el("header", { class: "pw-top" },
        this.menuButton(),
        el("button", { type: "button", class: "pw-back", "aria-label": "Back to the application", title: "Back to the application", onclick: () => this.onBack() }, icon("chevron", "icon-sm pw-back-icon")),
        el("span", { class: "pw-badge" }, appIcon(this.id, this.name)),
        el("div", { class: "pw-title" },
          el("span", { class: "pw-name", text: this.name }),
          el("span", { class: "pw-sub", text: "Uses the selected model · calls have a cost" })),
        el("span", { class: "pw-spacer" }),
        el("button", { type: "button", class: "btn pw-ghost", title: "Back to the initial example", onclick: () => this.resetAll() },
          icon("retry", "icon-sm pw-icon-narrow"), el("span", { class: "pw-label", text: "Reset" })),
        this.templatesBtn, this.schemaBtn, this.panelBtn, this.run),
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
      this.notify("Couldn't load the model list: using the default.");
    }
  }

  destroy() {
    clearTimeout(this.saveTimer);
    this.draft.save();
    this.unsubscribe();
    this.templatesMenu.close();
    this.templatesMenu.node.remove();
    this.board.destroy();
  }

  scheduleSave() {
    clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => this.draft.save(), SAVE_DELAY);
  }

  openTemplates() {
    const current = this.draft.config.template;
    this.templatesMenu.open(this.templatesBtn, [
      { title: "Templates" },
      ...TEMPLATES.map((template) => ({
        label: template.name, hint: template.hint, checked: template.id === current,
        onSelect: () => this.applyTemplate(template.id),
      })),
    ]);
  }

  /** Replaces schema, input text and system prompt with a template; the model and limits are kept. */
  applyTemplate(id) {
    const template = templateById(id);
    this.draft.applyTemplate(template);
    this.refreshAll();
    this.notify(`Template loaded: ${template.name}.`);
  }

  refreshAll() {
    this.board.select(null);
    this.board.render();
    this.board.fit();
    this.dock.result = null;
    this.dock.close();
    this.panel.show("testo");
  }

  resetAll() {
    this.draft.reset();
    this.refreshAll();
    this.notify("Initial example restored.");
  }

  async execute() {
    if (this.running) return;
    const { config, schema } = this.draft;
    if (!config.text.trim()) {
      this.panel.show("testo");
      this.node.classList.add("is-panel-open");
      this.notify("Write or upload a text to analyze.");
      return;
    }
    const problem = schema.root && schema.children(schema.root.id).length ? schema.problem() : "Add at least one field to the schema.";
    if (problem) {
      this.notify(problem);
      return;
    }
    this.running = true;
    this.run.disabled = true;
    this.run.lastChild.textContent = "Running…";
    this.dock.start();
    try {
      this.dock.finish(await runParser(this.service, this.draft));
    } catch (error) {
      log.error("execução falhou", error);
      this.dock.fail(error.message || "Run failed.");
    } finally {
      this.running = false;
      this.run.disabled = false;
      this.run.lastChild.textContent = "Run";
    }
  }
}
