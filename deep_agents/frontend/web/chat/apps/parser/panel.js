import { el } from "../../js/ui/dom.js";
import { toggle } from "../../js/ui/controls.js";
import { logger } from "../../js/core/log.js";
import { DEFAULT_PROMPT, SAMPLE_TEXT } from "./state.js";
import { TYPES } from "./schema.js";

const log = logger("parser:panel");
const MAX_FILE = 1024 * 1024;
const TABS = [["testo", "Testo"], ["modello", "Modello"], ["campo", "Campo"]];

const field = (label, hint, control) => el("div", { class: "pp-field" },
  el("div", { class: "pp-label", text: label }), control, hint && el("p", { class: "pp-hint", text: hint }));

const tokens = (text) => Math.ceil(text.length / 4);

/** Painel direito: texto a analisar, configuração do modelo e propriedades do campo selecionado. */
export class Panel {
  constructor({ draft, onNotice, onChange }) {
    Object.assign(this, { draft, onNotice, onChange });
    this.tab = "testo";
    this.selected = null;
    this.tabs = el("div", { class: "pp-tabs", role: "tablist" });
    this.body = el("div", { class: "pp-body" });
    this.node = el("aside", { class: "pp-panel", "aria-label": "Configurazione" }, this.tabs, this.body);
    this.draw();
  }

  setSelected(id) {
    this.selected = id;
    if (id && this.tab !== "campo") this.tab = "campo";
    else if (!id && this.tab === "campo") this.tab = "testo";
    this.draw();
  }

  refreshNode() {
    if (this.tab === "campo" && !this.editing) this.draw();
  }

  show(tab) {
    this.tab = tab;
    this.draw();
  }

  draw() {
    try {
      this.tabs.replaceChildren(...TABS.map(([key, text]) => el("button", {
        type: "button", role: "tab", class: "pp-tab", text, "aria-selected": String(key === this.tab),
        onclick: () => this.show(key),
      })));
      const views = { testo: () => this.textTab(), modello: () => this.modelTab(), campo: () => this.fieldTab() };
      this.body.replaceChildren(views[this.tab]());
    } catch (error) {
      log.error("pannello non disegnato", this.tab, error);
    }
  }

  commit(patch) {
    Object.assign(this.draft.config, patch);
    this.onChange();
  }

  /* ---------- testo ---------- */

  textTab() {
    const { config } = this.draft;
    const area = el("textarea", {
      class: "set-textarea pp-text", rows: 12, placeholder: "Incolla qui il testo da analizzare…", "aria-label": "Testo da analizzare",
    });
    area.value = config.text;
    const count = el("span", { class: "pp-count" });
    const refresh = () => { count.textContent = `${area.value.length.toLocaleString("it")} caratteri · ~${tokens(area.value).toLocaleString("it")} token`; };
    area.addEventListener("input", () => { refresh(); this.commit({ text: area.value, fileName: "" }); this.chip?.remove(); });
    refresh();
    const input = el("input", { type: "file", hidden: true, accept: ".txt,.md,.csv,.json,.log,.html,.xml,text/*" });
    input.addEventListener("change", async () => {
      const file = input.files?.[0];
      input.value = "";
      if (!file) return;
      if (file.size > MAX_FILE) return this.onNotice("Il file supera 1 MB.");
      try {
        const text = await file.text();
        area.value = text;
        refresh();
        this.commit({ text, fileName: file.name });
        this.draw();
      } catch (error) {
        log.error("arquivo não lido", file.name, error);
        this.onNotice("Impossibile leggere il file.");
      }
    });
    this.chip = config.fileName && el("div", { class: "pp-file" },
      el("span", { class: "pp-file-name", text: config.fileName }),
      el("button", { type: "button", class: "pp-link", text: "Rimuovi", onclick: () => { area.value = ""; this.commit({ text: "", fileName: "" }); this.draw(); } }));
    return el("div", { class: "pp-section" },
      field("Testo di input", "Incollalo qui oppure caricalo da un documento.", area),
      el("div", { class: "pp-row" }, count),
      this.chip,
      el("div", { class: "pp-actions" },
        el("button", { type: "button", class: "btn", text: "Carica documento", onclick: () => input.click() }),
        el("button", { type: "button", class: "btn", text: "Esempio", onclick: () => { this.commit({ text: SAMPLE_TEXT, fileName: "" }); this.draw(); } }),
        el("button", { type: "button", class: "btn", text: "Svuota", disabled: !config.text, onclick: () => { this.commit({ text: "", fileName: "" }); this.draw(); } })),
      input);
  }

  /* ---------- modello ---------- */

  modelTab() {
    const { config } = this.draft;
    const select = el("select", { class: "set-select pp-wide", "aria-label": "Modello" },
      ...this.draft.models.map((value) => el("option", { value, text: value.replace(":", " · ") })));
    select.value = config.model;
    select.addEventListener("change", () => this.commit({ model: select.value }));

    const max = el("input", { type: "number", class: "set-input pp-wide", min: 1, max: 64000, step: 64, "aria-label": "Token massimi" });
    max.value = config.maxTokens;
    max.addEventListener("change", () => {
      const value = Math.min(64000, Math.max(1, Math.round(Number(max.value) || 1024)));
      max.value = value;
      this.commit({ maxTokens: value });
    });

    const auto = config.temperature === null;
    const temp = el("input", { type: "range", class: "pp-range", min: 0, max: 1, step: 0.05, "aria-label": "Temperatura", disabled: auto });
    temp.value = auto ? 0.5 : config.temperature;
    const tempValue = el("span", { class: "pp-range-value", text: auto ? "auto" : Number(config.temperature).toFixed(2) });
    temp.addEventListener("input", () => { tempValue.textContent = Number(temp.value).toFixed(2); this.commit({ temperature: Number(temp.value) }); });
    const tempAuto = toggle("Temperatura predefinita del modello", auto, (value) => {
      this.commit({ temperature: value ? null : Number(temp.value) });
      this.draw();
    });

    const prompt = el("textarea", { class: "set-textarea pp-prompt", rows: 9, "aria-label": "System prompt" });
    prompt.value = config.systemPrompt;
    prompt.addEventListener("input", () => this.commit({ systemPrompt: prompt.value }));
    const file = el("input", { type: "file", hidden: true, accept: ".txt,.md,text/*" });
    file.addEventListener("change", async () => {
      const picked = file.files?.[0];
      file.value = "";
      if (!picked) return;
      if (picked.size > MAX_FILE) return this.onNotice("Il file supera 1 MB.");
      try {
        prompt.value = await picked.text();
        this.commit({ systemPrompt: prompt.value });
      } catch (error) {
        log.error("prompt não lido", picked.name, error);
        this.onNotice("Impossibile leggere il file.");
      }
    });

    const retries = el("select", { class: "set-select pp-wide", "aria-label": "Tentativi" },
      ...[0, 1, 2, 3].map((value) => el("option", { value, text: value === 0 ? "Nessuno" : `Fino a ${value}` })));
    retries.value = config.retries;
    retries.addEventListener("change", () => this.commit({ retries: Number(retries.value) }));

    return el("div", { class: "pp-section" },
      field("Modello", null, select),
      field("Token massimi in uscita", "Limite della risposta del modello.", max),
      field("Temperatura", "Alcuni modelli recenti non accettano una temperatura propria: lascia «predefinita».",
        el("div", {},
          el("div", { class: "pp-switch" }, el("span", { text: "Predefinita del modello" }), tempAuto),
          el("div", { class: "pp-range-row" }, temp, tempValue))),
      el("div", { class: "pp-field" },
        el("div", { class: "pp-label-row" },
          el("div", { class: "pp-label", text: "System prompt" }),
          el("span", { class: "pp-inline" },
            el("button", { type: "button", class: "pp-link", text: "Carica file", onclick: () => file.click() }),
            el("button", { type: "button", class: "pp-link", text: "Ripristina", onclick: () => { prompt.value = DEFAULT_PROMPT; this.commit({ systemPrompt: DEFAULT_PROMPT }); } }))),
        prompt, file),
      field("Nuovi tentativi", "Se il risultato non rispetta lo schema, il modello riprova con l'errore.", retries));
  }

  /* ---------- campo ---------- */

  fieldTab() {
    const { schema } = this.draft;
    const node = schema.get(this.selected);
    if (!node) {
      return el("div", { class: "pp-empty" },
        el("p", { class: "pp-empty-title", text: "Nessun campo selezionato" }),
        el("p", { class: "pp-hint", text: "Clicca un riquadro del quadro per modificarlo. Doppio clic sul nome per rinominarlo." }));
    }
    const isRoot = node.parentId === null;
    const name = el("input", { type: "text", class: "set-input pp-wide", "aria-label": "Nome del campo", spellcheck: "false" });
    name.value = node.name;
    name.addEventListener("focus", () => { this.editing = true; });
    name.addEventListener("blur", () => { this.editing = false; });
    name.addEventListener("input", () => {
      const value = name.value.trim().replace(/\s+/g, "_");
      if (value) schema.update(node.id, { name: value });
    });

    const type = el("select", { class: "set-select pp-wide", "aria-label": "Tipo", disabled: isRoot },
      ...Object.entries(TYPES).map(([key, info]) => el("option", { value: key, text: info.label })));
    type.value = node.type;
    type.addEventListener("change", () => {
      if (!schema.update(node.id, { type: type.value })) {
        type.value = node.type;
        this.onNotice("Elimina prima i campi contenuti: il nuovo tipo non può averne.");
      } else this.draw();
    });

    const desc = el("textarea", { class: "set-textarea", rows: 3, "aria-label": "Descrizione", placeholder: "Es. Nome e cognome della persona" });
    desc.value = node.description;
    desc.addEventListener("focus", () => { this.editing = true; });
    desc.addEventListener("blur", () => { this.editing = false; });
    desc.addEventListener("input", () => schema.update(node.id, { description: desc.value }));

    const parts = [
      field("Nome", "Diventa la chiave nel JSON.", name),
      field("Tipo", isRoot ? "L'elemento principale è sempre un oggetto." : null, type),
      field("Descrizione", "Aiuta il modello a capire cosa estrarre.", desc),
    ];
    if (node.type === "enum") {
      const options = el("textarea", { class: "set-textarea", rows: 4, "aria-label": "Valori ammessi" });
      options.value = (node.options ?? []).join("\n");
      options.addEventListener("focus", () => { this.editing = true; });
      options.addEventListener("blur", () => { this.editing = false; });
      options.addEventListener("input", () => schema.update(node.id, { options: options.value.split("\n").map((v) => v.trim()).filter(Boolean) }));
      parts.push(field("Valori ammessi", "Uno per riga.", options));
    }
    if (!isRoot && schema.get(node.parentId)?.type !== "array") {
      parts.push(el("div", { class: "pp-switch" },
        el("div", {}, el("div", { class: "pp-label", text: "Obbligatorio" }),
          el("p", { class: "pp-hint", text: "Il risultato è non valido se manca." })),
        toggle("Obbligatorio", node.required, (value) => schema.update(node.id, { required: value }))));
    }
    if (!isRoot) {
      parts.push(el("button", { type: "button", class: "btn btn-outline-danger pp-delete", text: "Elimina campo", onclick: () => schema.remove(node.id) }));
    }
    return el("div", { class: "pp-section" }, ...parts);
  }
}
