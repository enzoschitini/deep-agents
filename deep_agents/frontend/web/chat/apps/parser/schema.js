import { logger } from "../../js/core/log.js";

const log = logger("parser:schema");

export const NODE_W = 236;
export const NODE_H = 64;
const GAP_X = 96;
const GAP_Y = 28;

/** Tipos de nodo do esquema: `glyph` aparece no selo, `container` aceita filhos. */
export const TYPES = {
  object: { label: "Oggetto", glyph: "{ }", color: "#d97757", container: true, hint: "Raggruppa altri campi" },
  string: { label: "Testo", glyph: "Aa", color: "#6a9bcc", hint: "Una parola o una frase" },
  integer: { label: "Intero", glyph: "#", color: "#7c8f6a", hint: "Un numero senza decimali" },
  number: { label: "Decimale", glyph: "1.5", color: "#c9a14a", hint: "Un numero con decimali" },
  boolean: { label: "Sì / No", glyph: "✓", color: "#a3689b", hint: "Vero o falso" },
  enum: { label: "Scelta", glyph: "◉", color: "#b0705f", hint: "Un valore tra quelli indicati" },
  array: { label: "Lista", glyph: "[ ]", color: "#5f9ea0", container: true, single: true, hint: "Più elementi dello stesso tipo" },
};

export const isContainer = (type) => Boolean(TYPES[type]?.container);

const EXAMPLE = [
  { id: "n1", type: "object", name: "persona", description: "I dati della persona citata nel testo", required: true, parentId: null, x: 0, y: 0 },
  { id: "n2", type: "string", name: "nome", description: "Nome e cognome", required: true, parentId: "n1", x: 0, y: 0 },
  { id: "n3", type: "integer", name: "eta", description: "Età in anni", required: true, parentId: "n1", x: 0, y: 0 },
];

/** Esquema desenhado no quadro: uma árvore de campos. Só dados e regras, sem DOM. */
export class SchemaModel {
  constructor(nodes = null) {
    this.listeners = new Set();
    this.counter = 0;
    this.nodes = new Map();
    this.load(nodes?.length ? nodes : EXAMPLE, { silent: true });
    if (!nodes?.length) this.tidy({ silent: true });
  }

  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  emit(change = "schema") {
    for (const listener of this.listeners) {
      try {
        listener(change);
      } catch (error) {
        log.error("ouvinte do esquema falhou", error);
      }
    }
  }

  load(list, { silent = false } = {}) {
    this.nodes = new Map(list.map((node) => [node.id, { ...node }]));
    this.counter = Math.max(0, ...list.map((node) => Number(String(node.id).slice(1)) || 0));
    if (!silent) this.emit();
  }

  reset() {
    this.load(EXAMPLE, { silent: true });
    this.tidy({ silent: true });
    this.emit();
  }

  get root() {
    return [...this.nodes.values()].find((node) => node.parentId === null);
  }

  get(id) {
    return this.nodes.get(id);
  }

  children(id) {
    return [...this.nodes.values()].filter((node) => node.parentId === id);
  }

  isDescendant(id, ancestorId) {
    for (let node = this.get(id); node; node = this.get(node.parentId)) {
      if (node.parentId === ancestorId) return true;
    }
    return false;
  }

  canAdopt(parentId, childId = null) {
    const parent = this.get(parentId);
    if (!parent || !isContainer(parent.type)) return false;
    if (childId && (childId === parentId || this.isDescendant(parentId, childId))) return false;
    const siblings = this.children(parentId).filter((node) => node.id !== childId);
    return !(TYPES[parent.type].single && siblings.length >= 1);
  }

  uniqueName(parentId, base) {
    const taken = new Set(this.children(parentId).map((node) => node.name));
    let name = base;
    for (let i = 2; taken.has(name); i += 1) name = `${base}_${i}`;
    return name;
  }

  add(type, parentId, position = null) {
    if (!TYPES[type] || !this.canAdopt(parentId)) return null;
    const parent = this.get(parentId);
    const siblings = this.children(parentId);
    const last = siblings.at(-1);
    const id = `n${++this.counter}`;
    const node = {
      id, type, parentId, description: "", required: parent.type !== "array",
      name: parent.type === "array" ? "elemento" : this.uniqueName(parentId, type === "object" ? "gruppo" : "campo"),
      x: position?.x ?? parent.x + NODE_W + GAP_X,
      y: position?.y ?? (last ? last.y + NODE_H + GAP_Y : parent.y),
    };
    if (type === "enum") node.options = ["opzione_1", "opzione_2"];
    this.nodes.set(id, node);
    this.emit();
    return node;
  }

  update(id, patch) {
    const node = this.get(id);
    if (!node) return false;
    if (patch.type && patch.type !== node.type) {
      if (this.children(id).length && !isContainer(patch.type)) return false;
      if (patch.type === "enum" && !node.options) patch.options = ["opzione_1", "opzione_2"];
    }
    Object.assign(node, patch);
    this.emit("node");
    return true;
  }

  move(id, x, y) {
    const node = this.get(id);
    if (!node) return;
    Object.assign(node, { x, y });
    this.emit("move");
  }

  reparent(id, parentId, position = null) {
    const node = this.get(id);
    if (!node || node.parentId === null || !this.canAdopt(parentId, id)) return false;
    node.parentId = parentId;
    if (position) Object.assign(node, position);
    this.emit();
    return true;
  }

  remove(id) {
    const node = this.get(id);
    if (!node || node.parentId === null) return false;
    const doomed = [id, ...[...this.nodes.keys()].filter((other) => this.isDescendant(other, id))];
    for (const key of doomed) this.nodes.delete(key);
    this.emit();
    return true;
  }

  tidy({ silent = false } = {}) {
    let row = 0;
    const place = (node, depth) => {
      const kids = this.children(node.id);
      node.x = depth * (NODE_W + GAP_X);
      if (!kids.length) {
        node.y = row * (NODE_H + GAP_Y);
        row += 1;
        return;
      }
      for (const kid of kids) place(kid, depth + 1);
      node.y = (kids[0].y + kids.at(-1).y) / 2;
    };
    if (this.root) place(this.root, 0);
    if (!silent) this.emit();
  }

  toJSON() {
    return [...this.nodes.values()].map((node) => ({ ...node }));
  }

  /** JSON Schema do nó (a raiz por padrão): é o que o backend receberá no futuro. */
  toJsonSchema(id = this.root?.id) {
    const node = this.get(id);
    if (!node) return {};
    const out = {};
    if (node.type === "enum") Object.assign(out, { type: "string", enum: node.options ?? [] });
    else if (node.type === "object") {
      const kids = this.children(id);
      out.type = "object";
      out.properties = Object.fromEntries(kids.map((kid) => [kid.name, this.toJsonSchema(kid.id)]));
      out.required = kids.filter((kid) => kid.required).map((kid) => kid.name);
      out.additionalProperties = false;
    } else if (node.type === "array") {
      out.type = "array";
      const item = this.children(id)[0];
      out.items = item ? this.toJsonSchema(item.id) : {};
    } else out.type = node.type;
    if (node.description) out.description = node.description;
    return out;
  }

  /** Primeiro problema que impede a execução (objeto vazio, lista sem tipo de item), ou null. */
  problem() {
    for (const node of this.nodes.values()) {
      const kids = this.children(node.id).length;
      if (node.type === "object" && !kids) return `L'oggetto «${node.name}» non ha campi: aggiungine uno o eliminalo.`;
      if (node.type === "array" && !kids) return `La lista «${node.name}» non ha il tipo degli elementi: aggiungi un campo dentro.`;
      if (node.type === "enum" && !(node.options ?? []).length) return `La scelta «${node.name}» non ha valori ammessi.`;
    }
    return null;
  }

  /** Esquema no formato `$fields` do `json_to_model` do backend. */
  toSpec() {
    const root = this.root;
    if (!root) return {};
    const spec = { $name: "Risultato", $fields: this.specFields(root.id) };
    if (root.description) spec.$description = root.description;
    return spec;
  }

  specFields(id) {
    return Object.fromEntries(this.children(id).map((kid) => [kid.name, this.specOf(kid, true)]));
  }

  specOf(node, asField) {
    const mark = asField && !node.required ? "?" : "";
    const spec = {};
    if (node.type === "object") Object.assign(spec, { type: `object${mark}`, fields: this.specFields(node.id) }, node.description && asField ? { doc: node.description } : {});
    else if (node.type === "enum") Object.assign(spec, { type: `literal${mark}`, choices: node.options ?? [] });
    else if (node.type === "array") {
      const item = this.children(node.id)[0];
      Object.assign(spec, { type: `list${mark}` }, item ? { items: this.specOf(item, false) } : {});
    } else spec.type = `${{ string: "str", integer: "int", number: "float", boolean: "bool" }[node.type]}${mark}`;
    if (asField && node.description) spec.description = node.description;
    return spec;
  }
}
