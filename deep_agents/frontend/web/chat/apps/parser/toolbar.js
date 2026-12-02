import { el, icon } from "../../js/ui/dom.js";
import { TYPES } from "./schema.js";

const DRAG_THRESHOLD = 5;

/** Barra de tipos (à esquerda do quadro): clique adiciona, arrastar solta o campo onde se quiser. */
export function buildPalette(board) {
  const items = Object.entries(TYPES).map(([type, info]) => {
    const button = el("button", {
      type: "button", class: "pb-tool", title: `${info.label}: ${info.hint}`, "aria-label": `Aggiungi ${info.label}`,
      style: `--tone:${info.color}`,
    }, el("span", { class: "pb-glyph pb-glyph-sm", text: info.glyph }), el("span", { class: "pb-tool-label", text: info.label }));
    button.addEventListener("pointerdown", (event) => startDrag(event, type, info, board));
    button.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); board.addFromTool(type); }
    });
    return button;
  });
  return el("div", { class: "pb-palette", role: "toolbar", "aria-label": "Tipi di campo" },
    el("span", { class: "pb-palette-title", text: "Campi" }), ...items);
}

function startDrag(event, type, info, board) {
  if (event.button !== 0) return;
  event.preventDefault();
  const origin = { x: event.clientX, y: event.clientY };
  let ghost = null;
  const move = (next) => {
    if (!ghost && Math.hypot(next.clientX - origin.x, next.clientY - origin.y) < DRAG_THRESHOLD) return;
    ghost ??= document.body.appendChild(el("div", { class: "pb-ghost", style: `--tone:${info.color}` },
      el("span", { class: "pb-glyph pb-glyph-sm", text: info.glyph }), el("span", { text: info.label })));
    ghost.style.transform = `translate(${next.clientX + 12}px, ${next.clientY + 12}px)`;
    const over = board.node.getBoundingClientRect();
    const inside = next.clientX >= over.left && next.clientX <= over.right && next.clientY >= over.top && next.clientY <= over.bottom;
    if (inside) board.dropTarget(next.clientX, next.clientY, null, type);
    else board.markTarget(null);
  };
  const up = (next) => {
    removeEventListener("pointermove", move);
    removeEventListener("pointerup", up);
    removeEventListener("pointercancel", up);
    ghost?.remove();
    board.markTarget(null);
    if (!ghost) return board.addFromTool(type);
    const over = board.node.getBoundingClientRect();
    const inside = next.clientX >= over.left && next.clientX <= over.right && next.clientY >= over.top && next.clientY <= over.bottom;
    if (inside && next.type !== "pointercancel") board.addFromTool(type, { x: next.clientX, y: next.clientY });
  };
  addEventListener("pointermove", move);
  addEventListener("pointerup", up);
  addEventListener("pointercancel", up);
}

/** Controles de zoom e organização, no canto inferior esquerdo do quadro. */
export function buildZoomBar(board, schema) {
  const label = el("button", { type: "button", class: "pb-zoom-value", title: "Ripristina al 100%", onclick: () => board.zoomAt(1 / board.view.zoom) }, "100%");
  board.onZoom = (zoom) => { label.textContent = `${Math.round(zoom * 100)}%`; };
  const tool = (name, title, handler) => el("button", { type: "button", class: "pb-zoom-btn", title, "aria-label": title, onclick: handler }, icon(name));
  return el("div", { class: "pb-zoom", role: "group", "aria-label": "Vista" },
    tool("minus", "Riduci", () => board.zoomAt(1 / 1.25)),
    label,
    tool("plus", "Ingrandisci", () => board.zoomAt(1.25)),
    el("span", { class: "pb-zoom-sep" }),
    tool("fit", "Adatta alla vista", () => board.fit()),
    tool("tidy", "Ordina i campi", () => { schema.tidy(); board.fit(); }));
}
