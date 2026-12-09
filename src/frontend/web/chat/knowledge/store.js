import { logger } from "../js/core/log.js";

const log = logger("knowledge:store");
const POLL_MS = 2000;

export const LIMIT_BYTES = 50 * 1024 * 1024;
export const ACCEPTED = { txt: "TXT", pdf: "PDF", docx: "DOCX", csv: "CSV" };
export const ACCEPT_ATTR = Object.keys(ACCEPTED).map((ext) => `.${ext}`).join(",");

const uid = () => `local-${Math.random().toString(36).slice(2, 9)}`;
const extensionOf = (name) => (name.includes(".") ? name.split(".").pop().toLowerCase() : "");

/** Valida um arquivo escolhido: devolve o texto do problema, ou "" se puder entrar na base. */
export function problemWith(file, existing = []) {
  const ext = extensionOf(file.name);
  if (!(ext in ACCEPTED)) return `“${file.name}”: unsupported type. Use TXT, PDF, DOCX or CSV.`;
  if (file.size >= LIMIT_BYTES) return `“${file.name}”: must be smaller than 50 MB.`;
  if (file.size === 0) return `“${file.name}”: the file is empty.`;
  if (existing.some((item) => item.status !== "failed" && item.name.toLowerCase() === file.name.toLowerCase())) {
    return `“${file.name}”: already in this base.`;
  }
  return "";
}

/** Monta a entrada de um arquivo escolhido, ainda não enviado. */
export function toEntry(file) {
  return { id: uid(), name: file.name, ext: extensionOf(file.name), size: file.size, addedAt: Date.now(), status: "draft", file };
}

/**
 * Bases de conhecimento do servidor. Os arquivos são enviados um por vez; `uploads` guarda os que ainda estão a
 * caminho, para continuarem na tela entre uma leitura e outra do servidor. `api` é o `ApiClient`.
 */
export class KnowledgeStore {
  constructor(api) {
    this.api = api;
    this.bases = [];
    this.loaded = false;
    this.uploads = new Map();
    this.listeners = new Set();
    this.queue = Promise.resolve();
    this.timer = null;
  }

  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  emit() {
    for (const listener of this.listeners) {
      try {
        listener();
      } catch (error) {
        log.error("ouvinte das bases falhou", error);
      }
    }
  }

  get(id) {
    return this.bases.find((base) => base.id === id) ?? null;
  }

  list() {
    return [...this.bases].sort((a, b) => b.updatedAt - a.updatedAt);
  }

  async refresh() {
    const { bases } = await this.api.knowledgeBases();
    this.bases = bases.map((base) => this.merge(base));
    this.loaded = true;
    this.emit();
    this.poll();
  }

  /** Base do servidor com os arquivos que esta aba ainda está enviando. */
  merge(base) {
    const pending = this.uploads.get(base.id) ?? [];
    const files = base.files.map((file) => pending.find((entry) => entry.id === file.id) ?? file);
    return { ...base, files: [...files, ...pending.filter((entry) => !files.includes(entry))] };
  }

  /** Relê o servidor enquanto houver arquivo sendo processado por um envio de outra aba ou de antes de recarregar. */
  poll() {
    clearTimeout(this.timer);
    const elsewhere = this.bases.some((base) => base.files.some((file) =>
      file.status === "processing" && !(this.uploads.get(base.id) ?? []).includes(file)));
    if (!elsewhere) return;
    this.timer = setTimeout(() => this.refresh().catch((error) => log.error("bases não relidas", error)), POLL_MS);
  }

  async create({ name, description, files }) {
    const base = await this.api.createKnowledgeBase({ name: name.trim(), description: description.trim() });
    this.bases.push(base);
    this.addFiles(base.id, files);
    return base;
  }

  async update(id, changes) {
    await this.api.updateKnowledgeBase(id, changes);
    await this.refresh();
  }

  addFiles(id, entries) {
    const base = this.get(id);
    if (!base || !entries.length) return;
    const names = new Set(entries.map((entry) => entry.name.toLowerCase()));
    const stale = (file) => file.status === "failed" && names.has(file.name.toLowerCase());
    const pending = (this.uploads.get(id) ?? []).filter((file) => !stale(file));
    for (const entry of entries) entry.status = "queued";
    this.uploads.set(id, [...pending, ...entries]);
    base.files = [...base.files.filter((file) => !stale(file)), ...entries];
    this.emit();
    for (const entry of entries) this.queue = this.queue.then(() => this.send(id, entry));
  }

  /** Envia um arquivo e aplica na entrada cada evento da indexação. */
  async send(id, entry) {
    if (entry.cancelled) return;
    try {
      entry.status = "processing";
      entry.stage = "uploading";
      this.emit();
      for await (const event of this.api.uploadKnowledgeFile(id, entry.file)) {
        Object.assign(entry, event.file);
        this.emit();
      }
      if (entry.status === "processing") throw new Error("The connection closed before processing finished.");
      this.settle(id, entry);
      if (entry.cancelled) await this.api.deleteKnowledgeFile(id, entry.id);
    } catch (error) {
      log.error("arquivo não enviado", entry.name, error);
      Object.assign(entry, { status: "failed", error: error.message });
      this.emit();
    }
    await this.refresh().catch((error) => log.error("bases não relidas", error));
  }

  settle(id, entry) {
    this.uploads.set(id, (this.uploads.get(id) ?? []).filter((item) => item !== entry));
  }

  async removeFile(id, entry) {
    entry.cancelled = true;
    this.settle(id, entry);
    const base = this.get(id);
    if (!entry.id.startsWith("local-")) {
      await this.api.deleteKnowledgeFile(id, entry.id).catch((error) => {
        if (!error.message.startsWith("File not found")) throw error;
      });
    }
    if (base) base.files = base.files.filter((file) => file !== entry);
    await this.refresh();
  }

  async remove(id) {
    for (const entry of this.uploads.get(id) ?? []) entry.cancelled = true;
    await this.api.deleteKnowledgeBase(id);
    this.uploads.delete(id);
    this.bases = this.bases.filter((base) => base.id !== id);
    this.emit();
  }
}

export const summary = (base) => {
  const total = base.files.reduce((sum, file) => sum + file.size, 0);
  const pending = base.files.filter((file) => file.status === "processing" || file.status === "queued").length;
  const failed = base.files.filter((file) => file.status === "failed").length;
  return { count: base.files.length, total, pending, failed };
};
