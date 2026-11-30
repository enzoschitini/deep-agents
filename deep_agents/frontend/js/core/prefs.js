import { logger } from "./log.js";

const log = logger("prefs");

/** Preferenze di questo browser. Riceve lo storage (o null) e un prefisso; senza storage restano in memoria. */
export class Prefs {
  constructor(storage = Prefs.browserStorage(), prefix = "deep-agents:") {
    this.storage = storage;
    this.prefix = prefix;
    this.memory = new Map();
  }

  static browserStorage() {
    try {
      return globalThis.localStorage ?? null;
    } catch (error) {
      log.error("storage non disponibile", error);
      return null;
    }
  }

  get(key, fallback) {
    if (this.memory.has(key)) return this.memory.get(key);
    try {
      const raw = this.storage?.getItem(this.prefix + key);
      return raw == null ? fallback : JSON.parse(raw);
    } catch (error) {
      log.error(`preferenza ${key} non leggibile`, error);
      return fallback;
    }
  }

  clear() {
    this.memory.clear();
    try {
      const keys = Object.keys(this.storage ?? {}).filter((key) => key.startsWith(this.prefix));
      for (const key of keys) this.storage.removeItem(key);
    } catch (error) {
      log.error("preferenze non cancellate", error);
    }
  }

  set(key, value) {
    this.memory.set(key, value);
    try {
      this.storage?.setItem(this.prefix + key, JSON.stringify(value));
    } catch (error) {
      log.error(`preferenza ${key} non salvata`, error);
    }
  }
}
