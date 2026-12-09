const KEY = "knowledgeBases";

/** Bases marcadas para o chat, guardadas no navegador. `store` é o `KnowledgeStore`, que diz quais ainda existem. */
export class KnowledgeSelection {
  constructor(prefs, store) {
    Object.assign(this, { prefs, store });
  }

  ids() {
    const saved = this.prefs.get(KEY, []);
    const list = Array.isArray(saved) ? saved : [];
    return this.store.loaded ? list.filter((id) => this.store.get(id)) : list;
  }

  /** Bases marcadas que já foram lidas do servidor. */
  bases() {
    return this.ids().map((id) => this.store.get(id)).filter(Boolean);
  }

  toggle(id) {
    const ids = this.ids();
    this.prefs.set(KEY, ids.includes(id) ? ids.filter((item) => item !== id) : [...ids, id]);
  }
}
