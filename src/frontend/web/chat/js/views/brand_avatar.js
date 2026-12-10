import { el, icon } from "../ui/dom.js";

/** A logo do Deep Agents, desenhada em `icon.svg`. */
export function logoMark(className = "brand-avatar-logo") {
  return el("img", { class: className, src: "icon.svg", alt: "" });
}

/** Avatar da IA nos apps: a logo do Deep Agents com o brilho (estrela) no canto; ocupado, o brilho pulsa. */
export function brandAvatar(busy = false) {
  return el("span", { class: `brand-avatar${busy ? " is-busy" : ""}`, "aria-hidden": "true" },
    logoMark(), icon("sparkle", "brand-avatar-spark"));
}
