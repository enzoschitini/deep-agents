import { el, icon } from "../ui/dom.js";

const SVG = "http://www.w3.org/2000/svg";

/** Folhas de louro (allori) da coroa: [cx, cy, rx, ry, rotação]. */
const LAUREL_LEAVES = [
  [2.09, 10.93, 1.05, 2.5, -11.52],
  [4.65, 11.79, 1.05, 2.5, 48.48],
  [3.67, 8.62, 0.98, 2.34, 7.77],
  [5.81, 10.28, 0.98, 2.34, 67.77],
  [5.96, 6.74, 0.92, 2.19, 23.43],
  [7.57, 8.91, 0.92, 2.19, 83.43],
  [8.8, 5.31, 0.85, 2.03, 36.11],
  [9.89, 7.78, 0.85, 2.03, 96.11],
  [12.05, 4.4, 0.79, 1.88, 46.86],
  [12.67, 7.03, 0.79, 1.88, 106.86],
  [27.35, 11.79, 1.05, 2.5, -48.48],
  [29.91, 10.93, 1.05, 2.5, 11.52],
  [26.19, 10.28, 0.98, 2.34, -67.77],
  [28.33, 8.62, 0.98, 2.34, -7.77],
  [24.43, 8.91, 0.92, 2.19, -83.43],
  [26.04, 6.74, 0.92, 2.19, -23.43],
  [22.11, 7.78, 0.85, 2.03, -96.11],
  [23.2, 5.31, 0.85, 2.03, -36.11],
  [19.33, 7.03, 0.79, 1.88, -106.86],
  [19.95, 4.4, 0.79, 1.88, -46.86],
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
