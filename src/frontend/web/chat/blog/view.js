import { logger } from "../js/core/log.js";
import { byId, el, icon } from "../js/ui/dom.js";
import { Markdown } from "../js/ui/markdown.js";
import { CATEGORIES } from "./data.js";
import { categoryHref, cover, dot, emptyState, kicker, postCard, postHref } from "./cards.js";
import { Composer } from "./compose.js";
import { PostPage } from "./post.js";
import { BlogStore, categoryOf, formatDate } from "./store.js";

const log = logger("blog");

/**
 * Página do Blog: vitrine (destaque, últimos, tópicos, mais lidos), categoria, post e editor.
 * Só front-end: os posts de exemplo estão em `data.js` e os do usuário no localStorage (`BlogStore`).
 * Rotas (`route` = o que vem depois de `#blog/`): "", "category/<id>", "new", "edit/<id>", "<slug>".
 */
export class BlogView {
  constructor({ onNavigate, onMenu, onNotice, confirm, menu, loadImages, store = new BlogStore() }) {
    Object.assign(this, { onNavigate, onMenu, onNotice, confirm, menu, loadImages, store });
    this.main = byId("main");
    this.node = byId("blog");
    this.route = null;
    this.query = "";
    this.markdown = new Markdown();
    this.cleanup = null;
    this.composer = new Composer({ store, loadImages, onNotice, onNavigate });
    this.page = new PostPage({ store, markdown: this.markdown, onNavigate, onNotice, confirm, menu, menuButton: () => this.menuButton() });
  }

  get isOpen() {
    return this.route !== null;
  }

  open(route = "") {
    this.cleanup?.();
    this.cleanup = null;
    const changed = this.route !== route;
    this.route = route;
    this.main.dataset.panel = "blog";
    this.node.hidden = false;
    this.draw();
    if (changed) this.node.scrollTop = 0;
  }

  close() {
    if (!this.isOpen) return;
    this.cleanup?.();
    this.cleanup = null;
    this.route = null;
    this.query = "";
    if (this.main.dataset.panel === "blog") delete this.main.dataset.panel;
    this.node.hidden = true;
    this.node.replaceChildren();
  }

  draw() {
    try {
      const [head, rest] = this.route.split("/");
      let page;
      if (head === "") page = this.home();
      else if (head === "category") page = this.category(rest);
      else if (head === "new") page = this.composer.page(null);
      else if (head === "edit") page = this.composer.page(this.store.mine.find((item) => item.id === rest) ?? null);
      else page = this.post(head);
      this.node.replaceChildren(page);
    } catch (error) {
      log.error("página do blog não desenhada", this.route, error);
    }
  }

  menuButton() {
    return el("button", {
      type: "button", class: "icon-btn only-narrow", "aria-label": "Show sidebar", title: "Show sidebar",
      onclick: () => this.onMenu(),
    }, icon("panel"));
  }

  topbar(trail) {
    return el("header", { class: "blog-top" }, this.menuButton(), trail,
      el("a", { class: "btn btn-primary blog-write", href: "#blog/new" }, icon("pencil", "icon-sm"), el("span", { text: "Write a post" })));
  }

  /* ───────────── Vitrine ───────────── */

  home() {
    const results = el("div", { class: "blog-results" });
    const search = el("input", {
      type: "search", class: "blog-search-input", placeholder: "Search posts", "aria-label": "Search posts", value: this.query,
      oninput: (event) => { this.query = event.target.value; fill(); },
    });
    const fill = () => {
      const needle = this.query.trim().toLowerCase();
      results.replaceChildren(...(needle ? this.found(needle) : this.sections()));
    };
    fill();
    return el("div", { class: "blog-page" },
      this.topbar(el("div", { class: "blog-title" },
        el("p", { class: "blog-eyebrow", text: "Trasumanar · Blog" }),
        el("h1", { text: "Notes on AI, agents and the machinery behind them" }))),
      el("div", { class: "blog-toolbar" },
        el("label", { class: "blog-search" }, icon("search", "icon-sm"), search),
        this.topics(null)),
      results);
  }

  /** Faixa de categorias; `current` é o id da categoria aberta (null = Tudo). */
  topics(current) {
    const all = this.store.published().length;
    const link = (href, label, count, color, active) => el("a", {
      class: active ? "blog-topic active" : "blog-topic", href, "aria-current": active ? "page" : undefined,
    }, color ? dot(color) : null, el("span", { text: label }), el("span", { class: "blog-topic-count", text: String(count) }));
    return el("nav", { class: "blog-topics", "aria-label": "Categories" },
      link("#blog", "All", all, null, current === null),
      ...CATEGORIES.map((item) => link(categoryHref(item.id), item.name, this.store.count(item.id), item.color, current === item.id)));
  }

  found(needle) {
    const hits = this.store.published().filter((item) =>
      `${item.title} ${item.excerpt} ${item.tags.join(" ")} ${categoryOf(item.category).name}`.toLowerCase().includes(needle));
    if (!hits.length) return [emptyState("No posts found", "Try another word, or pick a category.")];
    return [el("div", { class: "blog-grid" }, ...hits.map((item) => postCard(item)))];
  }

  sections() {
    const featured = this.store.featured();
    const rest = this.store.published().filter((item) => item.id !== featured?.id);
    const drafts = this.store.drafts();
    return [
      featured ? this.hero(featured) : null,
      drafts.length ? this.block("Your drafts", el("div", { class: "blog-grid" }, ...drafts.map((item) => postCard(item)))) : null,
      this.block("Latest", this.latest(rest.slice(0, 8))),
      this.block("Browse by topic", el("div", { class: "blog-tiles" }, ...CATEGORIES.map((item) => this.tile(item)))),
      this.block("Most read", this.mostRead()),
    ].filter(Boolean);
  }

  block(title, content) {
    return el("section", { class: "blog-block" }, el("h2", { class: "blog-block-title", text: title }), content);
  }

  /** Destaque: capa larga com degradê e o texto por cima, como na janela de boas-vindas. */
  hero(item) {
    const category = categoryOf(item.category);
    return el("a", { class: "blog-hero", href: postHref(item) },
      cover(item.image, item.position, category.color, "blog-hero-cover"),
      el("div", { class: "blog-hero-body" },
        el("p", { class: "blog-hero-tag" }, dot(category.color), el("span", { text: `Featured · ${category.name}` })),
        el("h2", { class: "blog-hero-title", text: item.title }),
        el("p", { class: "blog-hero-excerpt", text: item.excerpt }),
        el("p", { class: "blog-hero-meta" }, el("span", { text: `${formatDate(item.date)} · ${item.minutes} min read` }),
          el("span", { class: "blog-hero-cta" }, "Read the post", icon("arrow", "icon-sm")))));
  }

  /** Grade de 6 colunas: os dois primeiros ocupam metade, os demais um terço. */
  latest(list) {
    if (!list.length) return emptyState("Nothing here yet", "Published posts show up here.");
    return el("div", { class: "blog-grid blog-grid-latest" },
      ...list.map((item, index) => postCard(item, { large: index < 2 })));
  }

  tile(category) {
    const node = el("a", { class: "blog-tile", href: categoryHref(category.id) },
      cover(category.image, category.position, category.color, "blog-tile-cover"),
      el("div", { class: "blog-tile-body" },
        el("h3", { text: category.name }),
        el("p", { text: category.blurb }),
        el("span", { class: "blog-tile-count", text: `${this.store.count(category.id)} posts` })));
    node.style.setProperty("--tint", category.color);
    return node;
  }

  mostRead() {
    const top = [...this.store.published()].sort((a, b) => (b.views ?? 0) - (a.views ?? 0)).slice(0, 5);
    return el("ol", { class: "blog-ranking" }, ...top.map((item, index) =>
      el("li", {}, el("a", { href: postHref(item) },
        el("span", { class: "blog-rank", text: String(index + 1).padStart(2, "0") }),
        el("span", { class: "blog-rank-body" }, el("span", { class: "blog-rank-title", text: item.title }), kicker(item, { date: true }))))));
  }

  /* ───────────── Categoria ───────────── */

  category(id) {
    const category = CATEGORIES.find((item) => item.id === id);
    if (!category) return this.missing("Category not found", "This category does not exist.");
    const posts = this.store.published().filter((item) => item.category === id);
    const banner = el("header", { class: "blog-banner" },
      cover(category.image, category.position, category.color, "blog-banner-cover"),
      el("div", { class: "blog-banner-body" },
        el("p", { class: "blog-eyebrow", text: "Topic" }),
        el("h1", { text: category.name }),
        el("p", { class: "blog-banner-blurb", text: category.blurb }),
        el("p", { class: "blog-banner-count", text: `${posts.length} ${posts.length === 1 ? "post" : "posts"}` })));
    return el("div", { class: "blog-page" },
      this.topbar(this.back("Blog", "#blog")),
      banner,
      el("div", { class: "blog-toolbar" }, this.topics(id)),
      posts.length ? el("div", { class: "blog-grid blog-grid-latest" }, ...posts.map((item, index) => postCard(item, { large: index < 2 })))
        : emptyState("No posts in this topic yet", "Write the first one."));
  }

  back(label, href) {
    return el("a", { class: "blog-back", href }, icon("chevron", "icon-sm blog-back-icon"), el("span", { text: label }));
  }

  missing(title, text) {
    return el("div", { class: "blog-page" }, this.topbar(this.back("Blog", "#blog")), emptyState(title, text));
  }

  /* ───────────── Post ───────────── */

  post(key) {
    const item = this.store.get(key);
    if (!item || (item.status === "draft" && item.seed)) return this.missing("Post not found", "This post does not exist or was deleted.");
    const { page, dispose } = this.page.render(item, this.topbar(this.back("Blog", "#blog")), this.node);
    this.cleanup = dispose;
    return page;
  }
}
