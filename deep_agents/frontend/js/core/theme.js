import { logger } from "./log.js";

const log = logger("theme");

export const THEMES = [["auto", "Automatico"], ["light", "Chiaro"], ["dark", "Scuro"]];

/** Tema della pagina. Riceve le preferenze e l'elemento radice; `set` accetta auto, light o dark. */
export class Theme {
  constructor(prefs, root = document.documentElement) {
    this.prefs = prefs;
    this.root = root;
  }

  get mode() {
    return this.prefs.get("theme", "auto");
  }

  set(mode) {
    try {
      this.prefs.set("theme", mode);
      if (mode === "auto") delete this.root.dataset.theme;
      else this.root.dataset.theme = mode;
    } catch (error) {
      log.error("tema non applicato", error);
    }
  }
}
