import { logger } from "../../core/log.js";
import { group, row } from "../../ui/controls.js";
import { el } from "../../ui/dom.js";

const log = logger("settings-data");

/** Conversazioni salvate (esporta, elimina) e preferenze di questo browser. */
export class DataSection {
  constructor({ store, actions }) {
    Object.assign(this, { store, actions });
  }

  render(container) {
    try {
      this.total = el("span", { class: "set-value" });
      this.exportLink = el("a", { class: "btn", href: "/api/export", download: "deep-agents-chat.json", text: "Esporta" });
      this.deleteButton = el("button", {
        type: "button", class: "btn btn-outline-danger", text: "Elimina tutte", onclick: () => this.actions.removeAll(),
      });
      container.append(
        group("Conversazioni",
          row("Chat salvate", "In deep_agents/data/, condivise con la CLI.", this.total),
          row("Esporta le chat", "Un file JSON con tutte le conversazioni e i messaggi.", this.exportLink),
          row("Elimina tutte le chat", "Anche per la CLI. Non si può annullare.", this.deleteButton)),
        group("Questo browser",
          row("Ripristina le preferenze", "Nome, foto, istruzioni e aspetto tornano ai valori iniziali. Le chat restano.",
            el("button", { type: "button", class: "btn", text: "Ripristina", onclick: () => this.actions.resetPreferences() }))));
      this.update(this.store.state, this.store.busy);
    } catch (error) {
      log.error("sezione non disegnata", error);
    }
  }

  update(state, busy) {
    const total = state.sessions.length;
    this.total.textContent = String(total);
    this.exportLink.toggleAttribute("aria-disabled", !total);
    this.deleteButton.disabled = busy || !total;
  }
}
