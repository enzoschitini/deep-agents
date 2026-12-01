import { isSendKey } from "../core/keys.js";
import { logger } from "../core/log.js";
import { byId, el } from "../ui/dom.js";

const log = logger("composer");

export const shortModel = (spec) => String(spec || "…").replace(/^[^:]+:/, "");

/** Riquadro di scrittura con menu "+", selettore del modello e suggerimenti. Le azioni arrivano da fuori. */
export class Composer {
  constructor({ menu, prefs, onSubmit, onStop, onModel }) {
    Object.assign(this, { menu, prefs, onSubmit, onStop, onModel });
    this.form = byId("form");
    this.input = byId("input");
    this.sendButton = byId("send");
    this.plusButton = byId("plusBtn");
    this.modelButton = byId("modelBtn");
    this.modelName = byId("modelName");
    this.chips = byId("chips");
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
    if (text) this.onSubmit(text);
  }

  openPlus() {
    this.menu.open(this.plusButton, [
      ...(this.suggestions.length ? [
        { title: "Suggerimenti" },
        ...this.suggestions.map(([, text]) => ({ label: text, onSelect: () => this.fill(text) })),
        { separator: true },
      ] : []),
      {
        label: "Mostra dettagli", hint: "File, chiamate al modello e ragionamento",
        checked: this.prefs.get("details", false), onSelect: () => this.setDetails(!this.prefs.get("details", false)),
      },
    ]);
  }

  openModels() {
    const specs = this.models.length ? this.models : [this.model];
    this.menu.open(this.modelButton, [
      { title: "Modello" },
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
    this.modelButton.title = model ? `Cambia modello (${model})` : "Cambia modello";
  }

  setModelPending(pending) {
    this.modelButton.setAttribute("aria-busy", String(pending));
  }

  setView(view) {
    this.input.placeholder = view === "home" ? "Come posso aiutarti oggi?" : "Rispondi…";
  }

  setBusy(busy) {
    this.busy = busy;
    this.sendButton.classList.toggle("busy", busy);
    this.sendButton.setAttribute("aria-label", busy ? "Interrompi la risposta" : "Invia messaggio");
    this.updateSend();
  }

  setDisabled(disabled) {
    try {
      this.input.disabled = disabled;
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
    this.input.value = "";
    this.resize();
  }

  focus() {
    this.input.focus({ preventScroll: true });
  }
}
