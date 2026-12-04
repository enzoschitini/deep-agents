import { logger } from "../../core/log.js";
import { group, row, toggle } from "../../ui/controls.js";
import { developerCard } from "../../ui/developer.js";
import { el } from "../../ui/dom.js";
import { shortModel } from "../composer.js";

const log = logger("settings-general");
export const MAX_INSTRUCTIONS = 4000;

const SHORTCUTS = [
  ["New chat", "Ctrl + Shift + O"], ["Search chats", "Ctrl + K"], ["Settings", "Ctrl + ,"],
  ["New line", "Shift + Enter"], ["Close menus and dialogs", "Esc"],
];

/** Profilo, istruzioni per l'agente, comportamento della chat e scorciatoie. */
export class GeneralSection {
  constructor({ prefs, photo, store, actions }) {
    Object.assign(this, { prefs, photo, store, actions });
  }

  render(container) {
    try {
      this.avatar = el("span", { class: "set-avatar" });
      this.removeButton = el("button", { type: "button", class: "btn", text: "Remove", onclick: () => this.actions.removePhoto() });
      this.pickButton = el("button", { type: "button", class: "btn", onclick: () => this.actions.pickPhoto() });
      this.model = el("select", { id: "setModel", class: "set-select", onchange: () => this.actions.changeModel(this.model.value) });
      container.append(this.profileGroup(), this.instructionsGroup(), this.chatGroup(), this.shortcutsGroup(), this.aboutGroup());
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
    return group("Profile",
      row("Photo", "Cropped to the center, stays in this browser.",
        el("div", { class: "set-photo" }, this.avatar, this.pickButton, this.removeButton)),
      row("Name", "Shown at the bottom of the sidebar.", this.textInput("setName", "name", "Your name"), { labelFor: "setName" }),
      row("What should I call you?", "Used in the greeting. Leave empty to use your name.",
        this.textInput("setNickname", "nickname", "For example, a nickname"), { labelFor: "setNickname" }));
  }

  instructionsGroup() {
    const area = el("textarea", {
      id: "setInstructions", class: "set-textarea", rows: 6, maxlength: MAX_INSTRUCTIONS,
      placeholder: "For example: answer directly, with Python examples.",
    });
    area.value = this.prefs.get("instructions", "");
    const counter = el("p", { class: "set-counter" });
    const refresh = () => { counter.textContent = `${area.value.length} / ${MAX_INSTRUCTIONS}`; };
    area.addEventListener("input", () => {
      this.prefs.set("instructions", area.value);
      refresh();
    });
    refresh();
    return group("Instructions for the agent",
      row("What it should always know or do",
        "Sent to the model with every message from this page. The CLI does not use them.",
        [area, counter].reduce((box, node) => (box.append(node), box), el("div", { class: "set-block" })),
        { stacked: true, labelFor: "setInstructions" }));
  }

  chatGroup() {
    const preference = (key, initial, label, hint) => row(label, hint,
      toggle(label, this.prefs.get(key, initial), (on) => this.actions.setPreference(key, on)));
    return group("Chat",
      row("Model", "Same as the picker under the chat: applies while the server is running.", this.model, { labelFor: "setModel" }),
      preference("enterSends", true, "Send with the Enter key", "When off, send with Ctrl + Enter."),
      preference("details", false, "Show details", "Files, model calls and reasoning between steps."),
      preference("suggestions", true, "Suggestions on the home screen", "The quick buttons under the message box."));
  }

  shortcutsGroup() {
    return group("Keyboard shortcuts",
      ...SHORTCUTS.map(([label, keys]) => row(label, null, el("kbd", { class: "set-kbd", text: keys }))));
  }

  aboutGroup() {
    return group("About",
      row("Developed by", "Design and development of this project.", developerCard()));
  }

  profileChanged() {
    const photo = this.photo.get();
    const name = this.prefs.get("name", "");
    this.avatar.replaceChildren(photo ? el("img", { src: photo, alt: "Your photo" }) : (name || "D").slice(0, 1).toUpperCase());
    this.pickButton.textContent = photo ? "Change photo" : "Upload photo";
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
