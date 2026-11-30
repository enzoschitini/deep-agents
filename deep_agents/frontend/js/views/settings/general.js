import { logger } from "../../core/log.js";
import { group, row, toggle } from "../../ui/controls.js";
import { el } from "../../ui/dom.js";
import { shortModel } from "../composer.js";

const log = logger("settings-general");
export const MAX_INSTRUCTIONS = 4000;

const SHORTCUTS = [
  ["Nuova chat", "Ctrl + Maiusc + O"], ["Cerca nelle chat", "Ctrl + K"], ["Impostazioni", "Ctrl + ,"],
  ["Vai a capo", "Maiusc + Invio"], ["Chiudi menu e finestre", "Esc"],
];

/** Profilo, istruzioni per l'agente, comportamento della chat e scorciatoie. */
export class GeneralSection {
  constructor({ prefs, photo, store, actions }) {
    Object.assign(this, { prefs, photo, store, actions });
  }

  render(container) {
    try {
      this.avatar = el("span", { class: "set-avatar" });
      this.removeButton = el("button", { type: "button", class: "btn", text: "Rimuovi", onclick: () => this.actions.removePhoto() });
      this.pickButton = el("button", { type: "button", class: "btn", onclick: () => this.actions.pickPhoto() });
      this.model = el("select", { id: "setModel", class: "set-select", onchange: () => this.actions.changeModel(this.model.value) });
      container.append(this.profileGroup(), this.instructionsGroup(), this.chatGroup(), this.shortcutsGroup());
      this.profileChanged();
      this.update(this.store.state, this.store.busy);
    } catch (error) {
      log.error("sezione non disegnata", error);
    }
  }

  textInput(id, key, placeholder) {
    const input = el("input", { id, type: "text", class: "set-input", maxlength: 80, placeholder, autocomplete: "off" });
    input.value = this.prefs.get(key, "");
    input.addEventListener("input", () => {
      this.prefs.set(key, input.value.trim());
      this.actions.profileChanged();
    });
    return input;
  }

  profileGroup() {
    return group("Profilo",
      row("Foto", "Ritagliata al centro, resta in questo browser.",
        el("div", { class: "set-photo" }, this.avatar, this.pickButton, this.removeButton)),
      row("Nome", "Mostrato in basso nella barra laterale.", this.textInput("setName", "name", "Il tuo nome"), { labelFor: "setName" }),
      row("Come vuoi che ti chiami", "Usato nel saluto. Vuoto: si usa il nome.",
        this.textInput("setNickname", "nickname", "Per esempio un soprannome"), { labelFor: "setNickname" }));
  }

  instructionsGroup() {
    const area = el("textarea", {
      id: "setInstructions", class: "set-textarea", rows: 6, maxlength: MAX_INSTRUCTIONS,
      placeholder: "Per esempio: rispondi in modo diretto, con esempi in Python.",
    });
    area.value = this.prefs.get("instructions", "");
    const counter = el("p", { class: "set-counter" });
    const refresh = () => { counter.textContent = `${area.value.length} / ${MAX_INSTRUCTIONS}`; };
    area.addEventListener("input", () => {
      this.prefs.set("instructions", area.value);
      refresh();
    });
    refresh();
    return group("Istruzioni per l'agente",
      row("Cosa deve sapere o fare sempre",
        "Vengono inviate al modello con ogni messaggio di questa pagina. La CLI non le usa.",
        [area, counter].reduce((box, node) => (box.append(node), box), el("div", { class: "set-block" })),
        { stacked: true, labelFor: "setInstructions" }));
  }

  chatGroup() {
    const preference = (key, initial, label, hint) => row(label, hint,
      toggle(label, this.prefs.get(key, initial), (on) => this.actions.setPreference(key, on)));
    return group("Chat",
      row("Modello", "Come dal selettore sotto la chat: vale finché il server resta acceso.", this.model, { labelFor: "setModel" }),
      preference("enterSends", true, "Invio con il tasto Invio", "Disattivato: invia con Ctrl + Invio."),
      preference("details", false, "Mostra dettagli", "File, chiamate al modello e ragionamento tra i passaggi."),
      preference("suggestions", true, "Suggerimenti nella home", "I pulsanti rapidi sotto il campo di scrittura."));
  }

  shortcutsGroup() {
    return group("Scorciatoie da tastiera",
      ...SHORTCUTS.map(([label, keys]) => row(label, null, el("kbd", { class: "set-kbd", text: keys }))));
  }

  profileChanged() {
    const photo = this.photo.get();
    const name = this.prefs.get("name", "");
    this.avatar.replaceChildren(photo ? el("img", { src: photo, alt: "La tua foto" }) : (name || "D").slice(0, 1).toUpperCase());
    this.pickButton.textContent = photo ? "Cambia foto" : "Carica foto";
    this.removeButton.hidden = !photo;
  }

  update(state, busy) {
    const specs = state.models?.length ? state.models : [state.model];
    this.model.replaceChildren(...specs.map((spec) => el("option", {
      value: spec, text: spec.includes(":") ? `${shortModel(spec)} (${spec.split(":")[0]})` : spec,
    })));
    this.model.value = state.model;
    this.model.disabled = busy || !state.model;
  }
}
