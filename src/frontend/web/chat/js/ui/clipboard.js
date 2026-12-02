import { logger } from "../core/log.js";
import { icon, iconButton } from "./dom.js";

const log = logger("clipboard");

export function copyButton(label, getText, className = "action") {
  const button = iconButton("copy", label, className, async () => {
    try {
      await navigator.clipboard.writeText(getText());
      button.replaceChildren(icon("check"));
    } catch (error) {
      log.error("copia non riuscita", error);
      button.replaceChildren(icon("x"));
    }
    setTimeout(() => button.replaceChildren(icon("copy")), 1500);
  });
  return button;
}
