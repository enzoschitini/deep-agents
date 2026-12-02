import { logger } from "./log.js";

const log = logger("theme");

export const THEMES = [["light", "Light"], ["auto", "Auto"], ["dark", "Dark"]];
export const FONTS = [["serif", "Serif"], ["sans", "Sans"], ["system", "System"]];
export const SIZES = [["small", "Small"], ["normal", "Normal"], ["large", "Large"]];

const OPTIONS = {
  theme: { initial: "auto", plain: "auto" },
  font: { initial: "serif", plain: "serif" },
  size: { initial: "normal", plain: "normal" },
};

/** Aspetto della pagina (tema, carattere e dimensione). Riceve le preferenze e l'elemento radice. */
export class Appearance {
  constructor(prefs, root = document.documentElement) {
    this.prefs = prefs;
    this.root = root;
  }

  get(name) {
    return this.prefs.get(name, OPTIONS[name].initial);
  }

  set(name, value) {
    try {
      this.prefs.set(name, value);
      if (value === OPTIONS[name].plain) delete this.root.dataset[name];
      else this.root.dataset[name] = value;
    } catch (error) {
      log.error(`aspetto ${name} non applicato`, error);
    }
  }
}
