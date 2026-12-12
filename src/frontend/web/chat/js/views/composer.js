import { isSendKey } from "../core/keys.js";
import { logger } from "../core/log.js";
import { byId, el } from "../ui/dom.js";
import { Dictation } from "./dictation.js";

const log = logger("composer");

export const shortModel = (spec) => String(spec || "…").replace(/^[^:]+:/, "");

/** Riquadro di scrittura con menu "+", selettore del modello e suggerimenti. Le azioni arrivano da fuori. */
export class Composer {
  constructor({ menu, prefs, knowledge, onSubmit, onStop, onModel, transcribe, onNotice }) {
    Object.assign(this, { menu, prefs, knowledge, onSubmit, onStop, onModel });
    this.form = byId("form");
    this.input = byId("input");
    this.sendButton = byId("send");
    this.plusButton = byId("plusBtn");
    this.modelButton = byId("modelBtn");
    this.modelName = byId("modelName");
    this.chips = byId("chips");
    this.picked = byId("pickedBases");
    this.dictation = new Dictation({
      button: byId("micBtn"), status: byId("micStatus"), input: this.input, transcribe, onNotice, onText: () => this.resize(),
    });
    this.busy = false;
    this.model = "";
    this.models = [];
    this.suggestions = [];
    this.bind();
    this.applyPreferences();
  }

  bind() {
    this.form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (this.busy) this.onStop();
      else this.submit();
    });
    this.input.addEventListener("input", () => this.resize());
    this.input.addEventListener("keydown", (event) => {
      if (!isSendKey(event, this.prefs.get("enterSends", true))) return;
      event.preventDefault();
      if (!this.busy) this.submit();
    });
    this.plusButton.addEventListener("click", () => this.openPlus());
    this.modelButton.addEventListener("click", () => this.openModels());
  }

  /** Suggerimenti dell'agente in uso: coppie [etichetta, testo]. */
  setSuggestions(suggestions) {
    const next = suggestions || [];
    if (JSON.stringify(next) === JSON.stringify(this.suggestions)) return;
    this.suggestions = next;
    this.chips.replaceChildren(...next.map(([label, text]) =>
      el("button", { type: "button", class: "chip", text: label, title: text, onclick: () => this.fill(text) })));
  }

  submit() {
    const text = this.input.value.trim();
    if (!text) return;
    this.dictation.cancel();
    this.onSubmit(text);
  }

  /** Relê as bases antes de abrir, para o menu mostrar as que existem agora. */
  async openPlus() {
    if (!this.menu.node.hidden && this.menu.anchor === this.plusButton) return this.menu.close();
    try {
      await this.knowledge.load();
    } catch (error) {
      log.error("bases não carregadas", error);
    }
    this.showPlus();
  }

  showPlus() {
    this.menu.open(this.plusButton, [
      { label: "Knowledge bases", hint: () => this.knowledgeSummary(), submenu: () => this.knowledgeItems() },
      { separator: true },
      ...(this.suggestions.length ? [
        { title: "Suggestions" },
        ...this.suggestions.map(([, text]) => ({ label: text, onSelect: () => this.fill(text) })),
        { separator: true },
      ] : []),
      {
        label: "Show details", hint: "Files, model calls and reasoning",
        checked: this.prefs.get("details", false), onSelect: () => this.setDetails(!this.prefs.get("details", false)),
      },
    ]);
  }

  knowledgeSummary() {
    const total = this.knowledge.list().length;
    if (!total) return "None yet";
    const on = this.knowledge.selected().length;
    return on ? `${on} of ${total} on` : "None on · nothing is searched";
  }

  /** Painel ao lado do "+": um toggle por base; ligar e desligar mantém tudo aberto. */
  knowledgeItems() {
    const bases = this.knowledge.list();
    if (!bases.length) return [{ label: "Create a knowledge base", icon: "plus", onSelect: () => this.knowledge.manage() }];
    const selected = this.knowledge.selected();
    return bases.map((base) => {
      const ready = base.files.filter((file) => file.status === "processed").length;
      return {
        label: base.name,
        hint: base.readonly ? "Default" : ready ? `${ready} ${ready === 1 ? "file" : "files"}` : "No processed files yet",
        switched: selected.includes(base.id),
        onSelect: () => this.toggleBase(base.id),
      };
    });
  }

  toggleBase(id) {
    this.knowledge.toggle(id);
    this.renderPicked();
  }

  /** Etiquetas das bases marcadas, ao lado do "+"; clicar tira a base. */
  renderPicked() {
    this.picked.replaceChildren(...this.knowledge.chosen().map((base) => el("button", {
      type: "button", class: "picked-base", title: `Remove “${base.name}” from the chat`,
      "aria-label": `Remove knowledge base ${base.name}`, onclick: () => this.toggleBase(base.id),
    }, el("span", { text: base.name }), el("span", { class: "picked-x", "aria-hidden": "true", text: "×" }))));
  }

  openModels() {
    const specs = this.models.length ? this.models : [this.model];
    this.menu.open(this.modelButton, [
      { title: "Model" },
      ...specs.map((spec) => ({
        label: shortModel(spec), hint: spec.includes(":") ? spec.split(":")[0] : "",
        checked: spec === this.model, onSelect: () => this.onModel(spec),
      })),
    ]);
  }

  setDetails(on) {
    this.prefs.set("details", on);
    this.applyPreferences();
  }

  applyPreferences() {
    document.body.classList.toggle("show-details", this.prefs.get("details", false));
    document.body.classList.toggle("hide-suggestions", !this.prefs.get("suggestions", true));
  }

  setModels(model, models) {
    this.model = model;
    this.models = models || [];
    this.modelName.textContent = shortModel(model);
    this.modelButton.title = model ? `Change model (${model})` : "Change model";
  }

  setModelPending(pending) {
    this.modelButton.setAttribute("aria-busy", String(pending));
  }

  setView(view) {
    this.input.placeholder = view === "home" ? "How can I help you today?" : "Reply…";
  }

  setBusy(busy) {
    this.busy = busy;
    this.sendButton.classList.toggle("busy", busy);
    this.sendButton.setAttribute("aria-label", busy ? "Stop the response" : "Send message");
    this.updateSend();
  }

  setDisabled(disabled) {
    try {
      this.input.disabled = disabled;
      this.dictation.setDisabled(disabled);
      this.plusButton.disabled = this.modelButton.disabled = disabled;
      this.updateSend();
    } catch (error) {
      log.error("composer non aggiornato", error);
    }
  }

  updateSend() {
    this.sendButton.disabled = !this.busy && (this.input.disabled || !this.input.value.trim());
  }

  resize() {
    this.input.style.height = "auto";
    this.input.style.height = `${this.input.scrollHeight}px`;
    this.updateSend();
  }

  fill(text) {
    this.input.value = text;
    this.resize();
    this.focus();
  }

  restore(text) {
    if (!this.input.value.trim()) this.fill(text);
  }

  clear() {
    this.dictation.cancel();
    this.input.value = "";
    this.resize();
  }

  focus() {
    this.input.focus({ preventScroll: true });
  }
}
