import { logger } from "./log.js";

const log = logger("api");

/** Unico punto che conosce le rotte del server e il flusso SSE. Riceve la funzione `fetch` da usare. */
export class ApiClient {
  constructor(fetchFn = (...args) => globalThis.fetch(...args)) {
    this.fetch = fetchFn;
  }

  async request(path, body) {
    try {
      const options = body === undefined ? {} : {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      };
      const response = await this.fetch(path, options);
      const data = await this.readJson(response);
      if (!response.ok) throw new Error(data.error || `error ${response.status}`);
      return data;
    } catch (error) {
      log.error(`richiesta ${path} fallita`, error);
      throw error;
    }
  }

  async readJson(response) {
    try {
      return await response.json();
    } catch (error) {
      log.info("risposta senza JSON", error);
      return {};
    }
  }

  state() { return this.request("/api/state"); }
  usage(period) { return this.request(`/api/usage?period=${encodeURIComponent(period)}`); }
  async images() { return (await this.request("/api/images")).images ?? []; }
  applications() { return this.request("/api/applications"); }
  applicationOptions(id) { return this.applicationCall(`/api/applications/${encodeURIComponent(id)}/options`); }
  runApplication(id, body) { return this.applicationCall(`/api/applications/${encodeURIComponent(id)}/run`, body); }

  /** Como `request`, mas um 404 da rota quase sempre é um servidor iniciado antes da rota existir. */
  async applicationCall(path, body) {
    try {
      return await this.request(path, body);
    } catch (error) {
      if (error.message === "not found") throw new Error("The server started with an older version: restart it and reload the page.");
      throw error;
    }
  }
  /** Envia o áudio gravado e devolve o texto falado. */
  async transcribe(blob) {
    try {
      const response = await this.fetch("/api/transcribe", {
        method: "POST", headers: { "Content-Type": blob.type }, body: blob,
      });
      const data = await this.readJson(response);
      if (response.status === 404) throw new Error("The server started with an older version: restart it and reload the page.");
      if (!response.ok) throw new Error(data.error || `error ${response.status}`);
      return data.text || "";
    } catch (error) {
      log.error("trascrizione fallita", error);
      throw error;
    }
  }

  stop() { return this.request("/api/chat/stop", {}); }
  agents() { return this.request("/api/agents"); }
  agent(id) { return this.request(`/api/agents/${encodeURIComponent(id)}`); }
  setAgent(id) { return this.request("/api/agent", { id }); }
  setModel(model) { return this.request("/api/model", { model }); }
  newSession() { return this.request("/api/session/new", {}); }
  resume(id) { return this.request("/api/session/resume", { id }); }
  rename(id, title) { return this.request("/api/session/rename", { id, title }); }
  star(id, starred) { return this.request("/api/session/star", { id, starred }); }
  setFolder(ids, folder) { return this.request("/api/session/folder", { ids, folder }); }
  remove(id) { return this.request("/api/session/delete", { id }); }
  removeAll() { return this.request("/api/session/delete_all", {}); }

  async fileResponse(id, options) {
    const response = await this.fetch(`/api/files/${encodeURIComponent(id)}`, options);
    if (!response.ok) throw new Error(`file not found (${response.status})`);
    return response;
  }

  async fileText(id) { return (await this.fileResponse(id)).text(); }
  async fileExists(id) { await this.fileResponse(id, { method: "GET" }); }
  filePreview(id) { return this.request(`/api/files/${encodeURIComponent(id)}/preview`); }

  knowledgeBases() { return this.request("/api/knowledge/bases"); }
  createKnowledgeBase(body) { return this.request("/api/knowledge/bases", body); }
  updateKnowledgeBase(id, body) { return this.request(`${this.knowledgePath(id)}/update`, body); }
  deleteKnowledgeBase(id) { return this.request(`${this.knowledgePath(id)}/delete`, {}); }
  deleteKnowledgeFile(id, fileId) { return this.request(`${this.knowledgePath(id)}/files/${encodeURIComponent(fileId)}/delete`, {}); }
  knowledgePath(id) { return `/api/knowledge/bases/${encodeURIComponent(id)}`; }

  async *uploadKnowledgeFile(id, file) {
    const response = await this.fetch(`${this.knowledgePath(id)}/files?name=${encodeURIComponent(file.name)}`, {
      method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file,
    });
    yield* this.events(response);
  }

  async *chat(body, signal) {
    const response = await this.fetch("/api/chat", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal,
    });
    yield* this.events(response);
  }

  /** Eventos de uma resposta SSE; resposta de erro vira exceção com a mensagem do servidor. */
  async *events(response) {
    if (!response.ok) throw new Error((await this.readJson(response)).error || `error ${response.status}`);
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) return;
      buffer += decoder.decode(value, { stream: true });
      let cut;
      while ((cut = buffer.indexOf("\n\n")) >= 0) {
        const event = this.parse(buffer.slice(0, cut));
        buffer = buffer.slice(cut + 2);
        if (event) yield event;
      }
    }
  }

  parse(block) {
    try {
      return JSON.parse(block.replace(/^data: /, ""));
    } catch (error) {
      log.error("evento illeggibile", block, error);
      return null;
    }
  }
}
