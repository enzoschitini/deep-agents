import { el, icon } from "../ui/dom.js";

const SVG = "http://www.w3.org/2000/svg";

/** A logo do Deep Agents (quadrado laranja com os olhos), em SVG. */
export function logoMark(className = "brand-avatar-logo") {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", "0 0 32 32");
  svg.setAttribute("class", className);
  svg.setAttribute("aria-hidden", "true");
  const parts = [
    ["rect", { x: 2, y: 2, width: 28, height: 28, rx: 9, fill: "#d97757" }],
    ["ellipse", { cx: 11, cy: 16, rx: 2.6, ry: 3.4, fill: "#14100e" }],
    ["ellipse", { cx: 21, cy: 16, rx: 2.6, ry: 3.4, fill: "#14100e" }],
  ];
  for (const [tag, attrs] of parts) {
    const node = document.createElementNS(SVG, tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    svg.append(node);
  }
  return svg;
}

/** Avatar da IA nos apps: a logo do Deep Agents com o brilho (estrela) no canto; ocupado, o brilho pulsa. */
export function brandAvatar(busy = false) {
  return el("span", { class: `brand-avatar${busy ? " is-busy" : ""}`, "aria-hidden": "true" },
    logoMark(), icon("sparkle", "brand-avatar-spark"));
}
