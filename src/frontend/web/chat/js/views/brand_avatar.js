import { el, icon } from "../ui/dom.js";

const SVG = "http://www.w3.org/2000/svg";

/** Folhas de louro (allori) da coroa: [cx, cy, rx, ry, rotação]. */
const LAUREL_LEAVES = [
  [1.98, 10.79, 1.35, 3.0, -11.52],
  [4.83, 11.74, 1.35, 3.0, 48.48],
  [5.95, 6.56, 1.18, 2.62, 23.43],
  [7.73, 8.97, 1.18, 2.62, 83.43],
  [12.12, 4.23, 1.01, 2.25, 46.86],
  [12.8, 7.15, 1.01, 2.25, 106.86],
  [27.17, 11.74, 1.35, 3.0, -48.48],
  [30.02, 10.79, 1.35, 3.0, 11.52],
  [24.27, 8.97, 1.18, 2.62, -83.43],
  [26.05, 6.56, 1.18, 2.62, -23.43],
  [19.2, 7.15, 1.01, 2.25, -106.86],
  [19.88, 4.23, 1.01, 2.25, -46.86],
];
const LAUREL_STEM = "M2.93 12.8L3.2 11.9L3.62 11.01L4.19 10.16L4.89 9.36L5.72 8.61L6.67 7.92L7.72 7.3L8.88 6.76L10.11 6.3L11.41 5.94L12.77 5.66L14.16 5.48M29.07 12.8L28.8 11.9L28.38 11.01L27.81 10.16L27.11 9.36L26.28 8.61L25.33 7.92L24.28 7.3L23.12 6.76L21.89 6.3L20.59 5.94L19.23 5.66L17.84 5.48";

/** A logo do Deep Agents (quadrado laranja com os olhos e a coroa de louros sobre a cabeça), em SVG. */
export function logoMark(className = "brand-avatar-logo") {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", "0 0 32 32");
  svg.setAttribute("class", className);
  svg.setAttribute("aria-hidden", "true");
  const parts = [
    ["rect", { x: 2, y: 4, width: 28, height: 26, rx: 9, fill: "#d97757" }],
    ["ellipse", { cx: 11, cy: 18.5, rx: 2.6, ry: 3.2, fill: "#14100e" }],
    ["ellipse", { cx: 21, cy: 18.5, rx: 2.6, ry: 3.2, fill: "#14100e" }],
    ["path", { d: LAUREL_STEM, fill: "none", stroke: "#2f5420", "stroke-width": 0.9, "stroke-linecap": "round" }],
    ...LAUREL_LEAVES.map(([cx, cy, rx, ry, rot]) => [
      "ellipse", { cx, cy, rx, ry, transform: `rotate(${rot} ${cx} ${cy})`, fill: "#7aa84f", stroke: "#2f5420", "stroke-width": 0.35 },
    ]),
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
