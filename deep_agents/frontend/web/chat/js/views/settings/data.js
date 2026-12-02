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
      this.exportLink = el("a", { class: "btn", href: "/api/export", download: "deep-agents-chat.json", text: "Export" });
      this.deleteButton = el("button", {
        type: "button", class: "btn btn-outline-danger", text: "Delete all", onclick: () => this.actions.removeAll(),
      });
      container.append(
        group("Conversations",
          row("Saved chats", "In deep_agents/data/, shared with the CLI.", this.total),
          row("Export chats", "A JSON file with all conversations and messages.", this.exportLink),
          row("Delete all chats", "Including from the CLI. This can't be undone.", this.deleteButton)),
        group("This browser",
          row("Reset preferences", "Name, photo, instructions and appearance go back to their defaults. Your chats are kept.",
            el("button", { type: "button", class: "btn", text: "Reset", onclick: () => this.actions.resetPreferences() }))));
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
