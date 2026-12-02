import { logger } from "./log.js";

const log = logger("store");

/** Stato dell'applicazione, copia di quello del server, più `busy` (turno in corso). Avvisa gli iscritti. */
export class Store {
  constructor() {
    this.state = { agent: "", model: "", models: [], suggestions: [], session: "", messages: [], sessions: [] };
    this.busy = false;
    this.listeners = new Set();
  }

  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  replace(state) {
    this.state = state;
    this.notify();
  }

  setBusy(busy) {
    this.busy = busy;
    this.notify();
  }

  current() {
    return this.state.sessions.find((session) => session.id === this.state.session) ?? null;
  }

  notify() {
    for (const listener of this.listeners) {
      try {
        listener(this.state, this.busy);
      } catch (error) {
        log.error("iscritto in errore", error);
      }
    }
  }
}

export const sessionName = (session) => session?.title || session?.preview || session?.id || "";
