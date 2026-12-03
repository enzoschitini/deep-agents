import { logger } from "../js/core/log.js";

const log = logger("knowledge:store");
const KEY = "deep-agents:knowledge";

export const LIMIT_BYTES = 50 * 1024 * 1024;
export const ACCEPTED = { txt: "TXT", pdf: "PDF", docx: "DOCX", csv: "CSV" };
export const ACCEPT_ATTR = Object.keys(ACCEPTED).map((ext) => `.${ext}`).join(",");

const SEED = [];

const uid = (prefix) => `${prefix}-${Math.random().toString(36).slice(2, 9)}`;
const extensionOf = (name) => (name.includes(".") ? name.split(".").pop().toLowerCase() : "");

/** Valida um arquivo escolhido: devolve o texto do problema, ou "" se puder entrar na base. */
export function problemWith(file, existing = []) {
  const ext = extensionOf(file.name);
  if (!(ext in ACCEPTED)) return `“${file.name}”: unsupported type. Use TXT, PDF, DOCX or CSV.`;
  if (file.size >= LIMIT_BYTES) return `“${file.name}”: must be smaller than 50 MB.`;
  if (file.size === 0) return `“${file.name}”: the file is empty.`;
  if (existing.some((item) => item.name.toLowerCase() === file.name.toLowerCase())) return `“${file.name}”: already in this base.`;
  return "";
}

/** Monta a entrada de um arquivo (só metadados: o conteúdo nunca sai do navegador). */
export function toEntry(file) {
  return { id: uid("f"), name: file.name, ext: extensionOf(file.name), size: file.size, addedAt: Date.now(), status: "processing" };
}

/** Falso processamento: cada arquivo "processando" vira "processado" depois de um tempo que cresce com o tamanho. */
export class Processor {
  constructor() {
    this.listeners = new Set();
    this.timers = new Map();
  }

  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  track(entry) {
    if (entry.status !== "processing" || this.timers.has(entry.id)) return;
    const delay = Math.min(1500 + (entry.size / (1024 * 1024)) * 350, 7000) + Math.random() * 1500;
    this.timers.set(entry.id, setTimeout(() => {
      this.timers.delete(entry.id);
      entry.status = "processed";
      for (const listener of this.listeners) listener(entry);
    }, delay));
  }

  forget(entry) {
    clearTimeout(this.timers.get(entry.id));
    this.timers.delete(entry.id);
  }
}

/** Bases de conhecimento de mentira: ficam no localStorage deste navegador (só nome, descrição e metadados dos arquivos). */
export class KnowledgeStore {
  constructor(storage = globalThis.localStorage) {
    this.storage = storage;
    this.processor = new Processor();
    this.listeners = new Set();
    this.bases = this.load();
    this.processor.subscribe(() => this.commit());
    for (const base of this.bases) for (const file of base.files) this.processor.track(file);
  }

  load() {
    try {
      const raw = this.storage?.getItem(KEY);
      return raw ? JSON.parse(raw) : structuredClone(SEED);
    } catch (error) {
      log.error("bases não lidas", error);
      return [];
    }
  }

  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  commit() {
    try {
      this.storage?.setItem(KEY, JSON.stringify(this.bases));
    } catch (error) {
      log.error("bases não salvas", error);
    }
    for (const listener of this.listeners) listener();
  }

  get(id) {
    return this.bases.find((base) => base.id === id) ?? null;
  }

  list() {
    return [...this.bases].sort((a, b) => b.updatedAt - a.updatedAt);
  }

  create({ name, description, files }) {
    const now = Date.now();
    const base = { id: uid("kb"), name: name.trim(), description: description.trim(), createdAt: now, updatedAt: now, files };
    this.bases.push(base);
    for (const file of files) this.processor.track(file);
    this.commit();
    return base;
  }

  update(id, { name, description }) {
    const base = this.get(id);
    if (!base) return;
    Object.assign(base, { name: name.trim(), description: description.trim(), updatedAt: Date.now() });
    this.commit();
  }

  addFiles(id, entries) {
    const base = this.get(id);
    if (!base) return;
    base.files.push(...entries);
    base.updatedAt = Date.now();
    for (const entry of entries) this.processor.track(entry);
    this.commit();
  }

  removeFile(id, fileId) {
    const base = this.get(id);
    const file = base?.files.find((item) => item.id === fileId);
    if (!file) return;
    this.processor.forget(file);
    base.files = base.files.filter((item) => item !== file);
    base.updatedAt = Date.now();
    this.commit();
  }

  remove(id) {
    const base = this.get(id);
    if (!base) return;
    for (const file of base.files) this.processor.forget(file);
    this.bases = this.bases.filter((item) => item !== base);
    this.commit();
  }
}

export const summary = (base) => {
  const total = base.files.reduce((sum, file) => sum + file.size, 0);
  const pending = base.files.filter((file) => file.status === "processing").length;
  return { count: base.files.length, total, pending };
};
