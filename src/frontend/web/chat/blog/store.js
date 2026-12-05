import { logger } from "../js/core/log.js";
import { CATEGORIES, SEED_POSTS } from "./data.js";

const log = logger("blog:store");
const KEY = "deep-agents:blog";
const WORDS_PER_MINUTE = 200;

export const imageUrl = (name) => `/image/${encodeURIComponent(name)}`;

/** "ritratto_sommerso_tra_ricci.png" -> "Ritratto sommerso tra ricci". */
export function imageLabel(name) {
  const text = name.replace(/\.[^.]+$/, "").replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export const categoryOf = (id) => CATEGORIES.find((item) => item.id === id) ?? CATEGORIES[0];

export function formatDate(iso) {
  const date = new Date(`${iso}T12:00:00`);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

export const readMinutes = (text) => Math.max(1, Math.round(String(text).split(/\s+/).filter(Boolean).length / WORDS_PER_MINUTE));

export const slugify = (text) => text.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "")
  .replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "post";

const today = () => new Date().toISOString().slice(0, 10);

/**
 * Posts do blog: os de exemplo (fixos) mais os publicados pelo usuário, guardados no localStorage.
 * Só front-end: nada sai do navegador.
 */
export class BlogStore {
  constructor(storage = globalThis.localStorage) {
    this.storage = storage;
    this.mine = this.load();
  }

  load() {
    try {
      const data = JSON.parse(this.storage.getItem(KEY) ?? "[]");
      return Array.isArray(data) ? data : [];
    } catch (error) {
      log.error("posts salvos ilegíveis", error);
      return [];
    }
  }

  save() {
    try {
      this.storage.setItem(KEY, JSON.stringify(this.mine));
      return true;
    } catch (error) {
      log.error("posts não gravados", error);
      return false;
    }
  }

  all() {
    return [...this.mine, ...SEED_POSTS];
  }

  /** Publicados, do mais novo ao mais antigo (os rascunhos só aparecem em `drafts`). */
  published() {
    return this.all().filter((item) => item.status === "published").sort((a, b) => b.date.localeCompare(a.date));
  }

  drafts() {
    return this.mine.filter((item) => item.status === "draft");
  }

  get(key) {
    return this.all().find((item) => item.slug === key || item.id === key) ?? null;
  }

  featured() {
    const list = this.published();
    return list.find((item) => item.featured) ?? list[0] ?? null;
  }

  related(item, count = 3) {
    const others = this.published().filter((other) => other.id !== item.id);
    const same = others.filter((other) => other.category === item.category);
    return [...same, ...others.filter((other) => other.category !== item.category)].slice(0, count);
  }

  neighbours(item) {
    const list = this.published();
    const index = list.findIndex((other) => other.id === item.id);
    return { newer: index > 0 ? list[index - 1] : null, older: index >= 0 ? list[index + 1] ?? null : null };
  }

  count(category) {
    return this.published().filter((item) => item.category === category).length;
  }

  /** Cria ou atualiza um post do usuário. Devolve o post gravado, ou null se o navegador recusou. */
  upsert(fields, id = "") {
    const body = fields.body.trim();
    const existing = this.mine.find((item) => item.id === id);
    const base = existing ?? { id: `u-${Math.random().toString(36).slice(2, 9)}`, date: today(), views: 0, author: "You" };
    const entry = {
      ...base, ...fields, body, minutes: readMinutes(`${fields.excerpt} ${body}`),
      slug: existing?.slug ?? this.uniqueSlug(fields.title),
      date: existing && existing.status === "published" ? existing.date : today(),
    };
    const before = this.mine;
    this.mine = existing ? this.mine.map((item) => (item.id === id ? entry : item)) : [entry, ...this.mine];
    if (this.save()) return entry;
    this.mine = before;
    return null;
  }

  uniqueSlug(title) {
    const base = slugify(title);
    let slug = base;
    for (let n = 2; this.get(slug) || ["new", "category", "edit"].includes(slug); n += 1) slug = `${base}-${n}`;
    return slug;
  }

  remove(id) {
    const before = this.mine;
    this.mine = this.mine.filter((item) => item.id !== id);
    if (this.mine.length === before.length) return false;
    if (this.save()) return true;
    this.mine = before;
    return false;
  }
}
