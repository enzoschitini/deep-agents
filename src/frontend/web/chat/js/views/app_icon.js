const SVG = "http://www.w3.org/2000/svg";

const PALETTE = ["#d97757", "#7c8f6a", "#6a9bcc", "#a3689b", "#c9a14a"];

const GLYPHS = {
  parser: [
    { d: "M20 12.5c-3.2 0-4.5 1.3-4.5 4.5v2.5c0 2.2-1 3.8-3 4.5 2 .7 3 2.300 3 4.500V31c0 3.200 1.300 4.500 4.500 4.500", w: 2.6 },
    { d: "M28 12.5c3.200 0 4.500 1.300 4.500 4.500v2.500c0 2.200 1 3.800 3 4.500-2 .7-3 2.300-3 4.500V31c0 3.200-1.300 4.500-4.500 4.500", w: 2.6 },
    { d: "M21.500 19h5", w: 2.400 },
    { d: "M21.500 24h5", w: 2.400 },
    { d: "M21.500 29h3", w: 2.400 },
  ],
  images: [
    { d: "M16 14.5h16a3 3 0 0 1 3 3v13a3 3 0 0 1-3 3H16a3 3 0 0 1-3-3v-13a3 3 0 0 1 3-3z", w: 2.4 },
    { d: "M13.5 29.5l6-6 5 5 3.5-3.5 6.5 6.5", w: 2.4 },
    { d: "M21 20.5h.01", w: 3.4 },
    { d: "M38.5 6.5v6M35.5 9.5h6", w: 2.2 },
  ],
  content: [
    { d: "M14 15.5h20a3 3 0 0 1 3 3v10a3 3 0 0 1-3 3H25.5l-6 5v-5H14a3 3 0 0 1-3-3v-10a3 3 0 0 1 3-3z", w: 2.4 },
    { d: "M17.5 22h13", w: 2.4 },
    { d: "M17.5 27h7", w: 2.4 },
    { d: "M39 5.5v6M36 8.5h6", w: 2.2 },
  ],
};

const COLORS = { parser: 0, images: 3, content: 2 };

const SQUIGGLES = ["M-2 38q6-8 12 0t12 0 12 0 12 0 12 0", "M-2 11q6-7 12 0t12 0 12 0 12 0 12 0"];

const hashOf = (text) => [...text].reduce((sum, char) => (sum * 31 + char.charCodeAt(0)) % 997, 7);

function node(tag, attrs) {
  const element = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, value);
  return element;
}

/** Ícone de uma aplicação: fundo colorido com o rabisco do Claude e um desenho do que ela faz (letra se não houver). */
export function appIcon(id, name = "") {
  const svg = node("svg", { viewBox: "0 0 48 48", class: "app-glyph", "aria-hidden": "true" });
  const color = id in COLORS ? PALETTE[COLORS[id]] : PALETTE[hashOf(id || name) % PALETTE.length];
  const clip = node("clipPath", { id: "app-glyph-clip" });
  clip.append(node("rect", { width: 48, height: 48, rx: 12 }));
  svg.append(node("defs", {}), node("rect", { width: 48, height: 48, rx: 12, fill: color }));
  svg.firstChild.append(clip);
  const art = node("g", { "clip-path": "url(#app-glyph-clip)", fill: "none", stroke: "#fff", "stroke-linecap": "round", "stroke-linejoin": "round" });
  for (const d of SQUIGGLES) art.append(node("path", { d, "stroke-width": 2.4, opacity: 0.22 }));
  const glyph = GLYPHS[id];
  if (glyph) {
    for (const { d, w } of glyph) art.append(node("path", { d, "stroke-width": w }));
  } else {
    const letter = node("text", { x: 24, y: 32, "text-anchor": "middle", fill: "#fff", stroke: "none", "font-size": 24, "font-family": "var(--serif)", "font-weight": 500 });
    letter.textContent = (name || "?").slice(0, 1).toUpperCase();
    art.append(letter);
  }
  svg.append(art);
  return svg;
}
