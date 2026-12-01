import { logger } from "../../core/log.js";
import { FONTS, SIZES, THEMES } from "../../core/theme.js";
import { choices, group, row, segmented } from "../../ui/controls.js";
import { el } from "../../ui/dom.js";

const log = logger("settings-appearance");

const themePreview = (mode) => el("span", { class: `theme-preview ${mode}`, "aria-hidden": "true" },
  el("i"), el("i"), el("i"));
const fontPreview = (font) => el("span", { class: `font-preview ${font}`, "aria-hidden": "true", text: "Aa" });

/** Tema, carattere e dimensione del testo, con un esempio che cambia subito. */
export class AppearanceSection {
  constructor({ appearance }) {
    this.appearance = appearance;
  }

  render(container) {
    try {
      const pick = (name) => (value) => this.appearance.set(name, value);
      container.append(
        group("Tema", choices("Tema", THEMES, this.appearance.get("theme"), themePreview, pick("theme"))),
        group("Carattere delle risposte", choices("Carattere delle risposte", FONTS, this.appearance.get("font"), fontPreview, pick("font"))),
        group("Lettura",
          row("Dimensione del testo", "Riguarda messaggi e risposte.",
            segmented("Dimensione del testo", SIZES, this.appearance.get("size"), pick("size"))),
          el("div", { class: "set-sample" },
            el("div", { class: "bubble", text: "Che cosa sono i subagent?" }),
            el("div", { class: "answer" }, el("p", { text: "Sono agenti a cui il principale delega un compito preciso, ognuno con i propri strumenti." })))));
    } catch (error) {
      log.error("sezione non disegnata", error);
    }
  }
}
