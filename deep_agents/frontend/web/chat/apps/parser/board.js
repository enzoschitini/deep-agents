import { el } from "../../js/ui/dom.js";
import { logger } from "../../js/core/log.js";
import { NODE_H, NODE_W, TYPES, isContainer } from "./schema.js";

const log = logger("parser:board");
const SVG = "http://www.w3.org/2000/svg";
const MIN_ZOOM = 0.25;
const MAX_ZOOM = 2;
const DRAG_THRESHOLD = 4;
const GRID = 24;

const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

/** Quadro infinito (arrastar para mover, roda para zoom) onde os nós do esquema são desenhados e arrastados. */
export class Board {
  constructor({ model, onSelect, onNotice }) {
    Object.assign(this, { model, onSelect, onNotice });
    this.view = { x: 0, y: 0, zoom: 1 };
    this.selected = null;
    this.elements = new Map();
    this.fitted = false;
    this.build();
    this.unsubscribe = model.subscribe((change) => this.render(change));
    this.observer = new ResizeObserver(() => this.onResize());
    this.observer.observe(this.node);
    this.render();
  }

  build() {
    this.edges = document.createElementNS(SVG, "svg");
    this.edges.setAttribute("class", "pb-edges");
    this.layer = el("div", { class: "pb-layer" });
    this.world = el("div", { class: "pb-world" }, this.edges, this.layer);
    this.popover = el("div", { class: "pb-popover", role: "menu", hidden: true });
    this.node = el("div", { class: "pb-board", tabindex: "0", "aria-label": "Quadro dello schema" }, this.world, this.popover);
    this.node.addEventListener("pointerdown", (event) => this.onBoardDown(event));
    this.node.addEventListener("wheel", (event) => this.onWheel(event), { passive: false });
    this.node.addEventListener("keydown", (event) => this.onKey(event));
    this.node.addEventListener("dblclick", (event) => this.onDouble(event));
    this.applyView();
  }

  destroy() {
    this.unsubscribe();
    this.observer.disconnect();
  }

  /* ---------- vista ---------- */

  applyView() {
    const { x, y, zoom } = this.view;
    this.world.style.transform = `translate(${x}px, ${y}px) scale(${zoom})`;
    const step = GRID * zoom;
    this.node.style.setProperty("--grid", `${step}px`);
    this.node.style.setProperty("--grid-x", `${x % step}px`);
    this.node.style.setProperty("--grid-y", `${y % step}px`);
    this.node.style.setProperty("--dot", `${Math.max(1, 1.4 * Math.min(zoom, 1.4))}px`);
    this.onZoom?.(zoom);
  }

  zoomAt(factor, cx = this.node.clientWidth / 2, cy = this.node.clientHeight / 2) {
    const zoom = clamp(this.view.zoom * factor, MIN_ZOOM, MAX_ZOOM);
    const ratio = zoom / this.view.zoom;
    this.view = { zoom, x: cx - (cx - this.view.x) * ratio, y: cy - (cy - this.view.y) * ratio };
    this.applyView();
  }

  fit() {
    const nodes = [...this.model.nodes.values()];
    const { clientWidth: width, clientHeight: height } = this.node;
    if (!nodes.length || !width || !height) return;
    const left = Math.min(...nodes.map((n) => n.x));
    const top = Math.min(...nodes.map((n) => n.y));
    const right = Math.max(...nodes.map((n) => n.x + NODE_W));
    const bottom = Math.max(...nodes.map((n) => n.y + NODE_H));
    const pad = 80;
    const zoom = clamp(Math.min((width - pad * 2) / (right - left), (height - pad * 2) / (bottom - top)), MIN_ZOOM, 1);
    this.view = { zoom, x: (width - (right - left) * zoom) / 2 - left * zoom, y: (height - (bottom - top) * zoom) / 2 - top * zoom };
    this.applyView();
  }

  onResize() {
    if (this.fitted || !this.node.clientWidth) return;
    this.fitted = true;
    this.fit();
  }

  toWorld(clientX, clientY) {
    const box = this.node.getBoundingClientRect();
    return { x: (clientX - box.left - this.view.x) / this.view.zoom, y: (clientY - box.top - this.view.y) / this.view.zoom };
  }

  centerWorld() {
    const box = this.node.getBoundingClientRect();
    return this.toWorld(box.left + box.width / 2, box.top + box.height / 2);
  }

  /* ---------- desenho ---------- */

  render(change = "schema") {
    try {
      const present = new Set(this.model.nodes.keys());
      for (const [id, element] of this.elements) {
        if (present.has(id)) continue;
        element.remove();
        this.elements.delete(id);
        if (this.selected === id) this.select(null);
      }
      for (const node of this.model.nodes.values()) this.syncNode(node);
      this.drawEdges();
      if (change === "schema" && this.selected && !this.model.get(this.selected)) this.select(null);
    } catch (error) {
      log.error("quadro não desenhado", error);
    }
  }

  syncNode(node) {
    let card = this.elements.get(node.id);
    if (!card) {
      card = this.createCard(node.id);
      this.elements.set(node.id, card);
      this.layer.append(card);
    }
    const spec = TYPES[node.type];
    card.dataset.type = node.type;
    card.style.setProperty("--tone", spec.color);
    card.style.transform = `translate(${node.x}px, ${node.y}px)`;
    card.classList.toggle("is-selected", this.selected === node.id);
    card.querySelector(".pb-glyph").textContent = spec.glyph;
    const name = card.querySelector(".pb-name");
    if (!name.isContentEditable) name.textContent = node.name;
    const kids = this.model.children(node.id).length;
    const root = node.parentId === null;
    const parts = [spec.label];
    if (spec.container) parts.push(kids === 1 ? "1 campo" : `${kids} campi`);
    if (!root && node.required) parts.push("obbligatorio");
    card.querySelector(".pb-meta").textContent = parts.join(" · ");
    const add = card.querySelector(".pb-add");
    add.hidden = !this.model.canAdopt(node.id);
  }

  createCard(id) {
    const card = el("article", { class: "pb-node", "data-id": id },
      el("span", { class: "pb-glyph", "aria-hidden": "true" }),
      el("span", { class: "pb-text" }, el("span", { class: "pb-name" }), el("span", { class: "pb-meta" })),
      el("button", { type: "button", class: "pb-add", title: "Aggiungi un campo dentro", "aria-label": "Aggiungi un campo dentro", text: "+" }));
    card.addEventListener("pointerdown", (event) => this.onNodeDown(event, id));
    card.querySelector(".pb-add").addEventListener("pointerdown", (event) => event.stopPropagation());
    card.querySelector(".pb-add").addEventListener("click", (event) => {
      event.stopPropagation();
      this.openPopover(id, event.currentTarget);
    });
    return card;
  }

  drawEdges() {
    const paths = [];
    for (const node of this.model.nodes.values()) {
      const parent = this.model.get(node.parentId);
      if (!parent) continue;
      const x1 = parent.x + NODE_W;
      const y1 = parent.y + NODE_H / 2;
      const x2 = node.x;
      const y2 = node.y + NODE_H / 2;
      const reach = Math.max(40, Math.abs(x2 - x1) / 2);
      const path = document.createElementNS(SVG, "path");
      path.setAttribute("d", `M${x1} ${y1} C${x1 + reach} ${y1} ${x2 - reach} ${y2} ${x2} ${y2}`);
      path.setAttribute("class", this.selected === node.id || this.selected === parent.id ? "pb-edge is-hot" : "pb-edge");
      paths.push(path);
    }
    this.edges.replaceChildren(...paths);
  }

  /* ---------- seleção ---------- */

  select(id) {
    if (this.selected === id) return;
    this.selected = id;
    for (const [key, card] of this.elements) card.classList.toggle("is-selected", key === id);
    this.drawEdges();
    this.onSelect?.(id);
  }

  /* ---------- gestos ---------- */

  onBoardDown(event) {
    if (event.button !== 0 || event.target.closest(".pb-popover")) return;
    this.closePopover();
    if (event.target.closest(".pb-node")) return;
    this.select(null);
    this.node.focus({ preventScroll: true });
    const start = { x: event.clientX, y: event.clientY, view: { ...this.view } };
    this.node.classList.add("is-panning");
    this.track(event, (move) => {
      this.view = { ...start.view, x: start.view.x + move.clientX - start.x, y: start.view.y + move.clientY - start.y };
      this.applyView();
    }, () => this.node.classList.remove("is-panning"));
  }

  onWheel(event) {
    event.preventDefault();
    const box = this.node.getBoundingClientRect();
    this.zoomAt(Math.exp(-event.deltaY * (event.ctrlKey ? 0.01 : 0.0015)), event.clientX - box.left, event.clientY - box.top);
  }

  onKey(event) {
    if (event.target !== this.node) return;
    if ((event.key === "Delete" || event.key === "Backspace") && this.selected) this.removeSelected();
    else if (event.key === "Escape") this.select(null);
  }

  removeSelected() {
    if (!this.selected) return;
    if (!this.model.remove(this.selected)) this.onNotice?.("L'oggetto principale non si può eliminare.");
  }

  onDouble(event) {
    const card = event.target.closest(".pb-node");
    if (card && event.target.closest(".pb-name")) this.rename(card.dataset.id);
  }

  rename(id) {
    const name = this.elements.get(id)?.querySelector(".pb-name");
    if (!name || name.isContentEditable) return;
    const before = this.model.get(id).name;
    name.contentEditable = "plaintext-only";
    name.focus();
    getSelection().selectAllChildren(name);
    const finish = (save) => {
      name.contentEditable = "false";
      name.removeEventListener("blur", onBlur);
      name.removeEventListener("keydown", onKey);
      const value = name.textContent.trim().replace(/\s+/g, "_");
      if (save && value && value !== before) this.model.update(id, { name: value });
      else name.textContent = before;
      this.node.focus({ preventScroll: true });
    };
    const onBlur = () => finish(true);
    const onKey = (event) => {
      if (event.key === "Enter") { event.preventDefault(); finish(true); }
      else if (event.key === "Escape") finish(false);
      event.stopPropagation();
    };
    name.addEventListener("blur", onBlur);
    name.addEventListener("keydown", onKey);
  }

  onNodeDown(event, id) {
    if (event.button !== 0 || event.target.closest(".pb-add") || event.target.isContentEditable) return;
    event.stopPropagation();
    this.closePopover();
    this.select(id);
    this.node.focus({ preventScroll: true });
    const node = this.model.get(id);
    const origin = { x: node.x, y: node.y };
    const start = { x: event.clientX, y: event.clientY };
    const card = this.elements.get(id);
    let moved = false;
    let target = null;
    this.track(event, (move) => {
      const dx = move.clientX - start.x;
      const dy = move.clientY - start.y;
      if (!moved && Math.hypot(dx, dy) < DRAG_THRESHOLD) return;
      moved = true;
      card.classList.add("is-dragging");
      node.x = origin.x + dx / this.view.zoom;
      node.y = origin.y + dy / this.view.zoom;
      card.style.transform = `translate(${node.x}px, ${node.y}px)`;
      this.drawEdges();
      target = this.dropTarget(move.clientX, move.clientY, id);
    }, () => {
      card.classList.remove("is-dragging");
      this.markTarget(null);
      if (!moved) return;
      if (target && node.parentId !== null) {
        const placed = this.model.reparent(id, target, { x: node.x, y: node.y });
        if (!placed) this.onNotice?.("Qui non si può spostare.");
      } else this.model.move(id, node.x, node.y);
    });
  }

  dropTarget(clientX, clientY, ignoreId = null, type = null) {
    const hit = document.elementsFromPoint(clientX, clientY).find((item) => item.matches?.(".pb-node") && item.dataset.id !== ignoreId);
    const id = hit?.dataset.id;
    const ok = id && this.model.canAdopt(id, ignoreId) && (!type || isContainer(this.model.get(id).type));
    this.markTarget(ok ? id : null);
    return ok ? id : null;
  }

  markTarget(id) {
    for (const [key, card] of this.elements) card.classList.toggle("is-target", key === id);
  }

  /** Acompanha o ponteiro até soltar; `move` e `done` recebem os eventos. */
  track(event, move, done) {
    const pointer = event.pointerId;
    const onMove = (next) => { if (next.pointerId === pointer) move(next); };
    const onUp = (next) => {
      if (next.pointerId !== pointer) return;
      removeEventListener("pointermove", onMove);
      removeEventListener("pointerup", onUp);
      removeEventListener("pointercancel", onUp);
      done(next);
    };
    addEventListener("pointermove", onMove);
    addEventListener("pointerup", onUp);
    addEventListener("pointercancel", onUp);
  }

  /* ---------- novos campos ---------- */

  /** Chamado pela barra de ferramentas: `point` null = clique simples, senão ponto onde foi solto. */
  addFromTool(type, point = null) {
    let parentId = null;
    let position = null;
    if (point) {
      const world = this.toWorld(point.x, point.y);
      position = { x: world.x - NODE_W / 2, y: world.y - NODE_H / 2 };
      parentId = this.dropTarget(point.x, point.y, null, type);
      this.markTarget(null);
      if (parentId) position = null;
    }
    parentId ??= this.defaultParent();
    if (!parentId) {
      this.onNotice?.("Non c'è un oggetto o una lista con spazio libero: selezionane uno.");
      return null;
    }
    const node = this.model.add(type, parentId, position);
    if (node) {
      this.select(node.id);
      this.reveal(node);
    }
    return node;
  }

  defaultParent() {
    const chosen = this.selected && this.model.canAdopt(this.selected) ? this.selected : null;
    if (chosen) return chosen;
    const root = this.model.root;
    return root && this.model.canAdopt(root.id) ? root.id : null;
  }

  reveal(node) {
    const x = node.x * this.view.zoom + this.view.x;
    const y = node.y * this.view.zoom + this.view.y;
    const { clientWidth: width, clientHeight: height } = this.node;
    const margin = 90;
    if (x < margin || y < margin || x + NODE_W * this.view.zoom > width - margin || y + NODE_H * this.view.zoom > height - margin) {
      this.view.x += clamp(width / 2 - (x + (NODE_W * this.view.zoom) / 2), -width, width) * (x < margin || x > width - margin ? 1 : 0);
      this.view.y += clamp(height / 2 - (y + (NODE_H * this.view.zoom) / 2), -height, height) * (y < margin || y > height - margin ? 1 : 0);
      this.applyView();
    }
  }

  openPopover(id, anchor) {
    const spec = this.popover;
    if (!spec.hidden && spec.dataset.for === id) return this.closePopover();
    const types = Object.entries(TYPES).map(([type, info]) => el("button", {
      type: "button", role: "menuitem", class: "pb-pop-item",
      onclick: () => {
        this.closePopover();
        this.select(id);
        const node = this.model.add(type, id);
        if (node) { this.select(node.id); this.reveal(node); }
      },
    }, el("span", { class: "pb-glyph pb-glyph-sm", style: `--tone:${info.color}`, text: info.glyph }), el("span", { text: info.label })));
    spec.replaceChildren(...types);
    spec.dataset.for = id;
    const box = this.node.getBoundingClientRect();
    const rect = anchor.getBoundingClientRect();
    spec.hidden = false;
    spec.style.left = `${Math.min(rect.right - box.left + 8, box.width - spec.offsetWidth - 8)}px`;
    spec.style.top = `${Math.min(Math.max(rect.top - box.top - 8, 8), box.height - spec.offsetHeight - 8)}px`;
  }

  closePopover() {
    this.popover.hidden = true;
    delete this.popover.dataset.for;
  }
}
