import { logger } from "../core/log.js";
import { byId } from "./dom.js";

const log = logger("dialog");

/** Finestra di conferma e di testo. `confirm` risolve true o false; `prompt` risolve il testo o null. */
export class Dialog {
  constructor(node = byId("dialog")) {
    this.node = node;
    this.form = node.querySelector("form");
    this.title = node.querySelector("h2");
    this.text = node.querySelector("p");
    this.input = node.querySelector("input");
    this.ok = node.querySelector('[type="submit"]');
    this.cancel = node.querySelector('[type="button"]');
  }

  confirm({ title, text = "", okLabel = "OK", danger = false }) {
    return this.show({ title, text, okLabel, danger, value: null }).then((result) => result !== null);
  }

  prompt({ title, text = "", okLabel = "Salva", value = "" }) {
    return this.show({ title, text, okLabel, danger: false, value });
  }

  show({ title, text, okLabel, danger, value }) {
    return new Promise((resolve) => {
      const asksText = value !== null;
      const finish = (result) => {
        this.form.onsubmit = this.cancel.onclick = this.node.oncancel = null;
        if (this.node.open) this.node.close();
        resolve(result);
      };
      try {
        this.title.textContent = title;
        this.text.textContent = text;
        this.ok.textContent = okLabel;
        this.ok.className = danger ? "btn btn-danger" : "btn btn-primary";
        this.input.hidden = !asksText;
        this.input.value = asksText ? value : "";
        this.form.onsubmit = (event) => {
          event.preventDefault();
          finish(asksText ? this.input.value.trim() : "");
        };
        this.cancel.onclick = () => finish(null);
        this.node.oncancel = (event) => {
          event.preventDefault();
          finish(null);
        };
        this.node.showModal();
        if (asksText) this.input.select();
        else this.cancel.focus();
      } catch (error) {
        log.error("finestra non aperta", error);
        finish(null);
      }
    });
  }
}
