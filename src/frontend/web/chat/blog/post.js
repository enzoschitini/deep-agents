import { el, icon } from "../js/ui/dom.js";
import { categoryHref, cover, dot, kicker, postCard, postHref } from "./cards.js";
import { AUTHOR } from "./data.js";
import { categoryOf, formatDate } from "./store.js";

/** Página de leitura de um post: capa, título, texto em Markdown, autor, vizinhos e posts relacionados. */
export class PostPage {
  constructor({ store, markdown, onNavigate, onNotice, confirm, menu }) {
    Object.assign(this, { store, markdown, onNavigate, onNotice, confirm, menu });
  }

  /** Devolve a página e a função que desfaz o que ela ligou fora dela (o rolar da tela). */
  render(item, topbar, scroller) {
    const category = categoryOf(item.category);
    const bar = el("div", { class: "blog-progress-bar" });
    const body = el("div", { class: "answer blog-prose" });
    body.append(this.markdown.render(item.body));
    const { newer, older } = this.store.neighbours(item);
    const page = el("article", { class: "blog-page blog-post" },
      el("div", { class: "blog-progress", "aria-hidden": "true" }, bar),
      topbar,
      cover(item.image, item.position, category.color, "blog-post-cover"),
      el("header", { class: "blog-post-head" },
        el("a", { class: "blog-post-cat", href: categoryHref(category.id) }, dot(category.color), el("span", { text: category.name })),
        el("h1", { text: item.title }),
        el("p", { class: "blog-post-lead", text: item.excerpt }),
        this.byline(item)),
      body,
      el("footer", { class: "blog-post-foot" },
        el("div", { class: "blog-tags" }, ...item.tags.map((tag) => el("span", { class: "blog-tag", text: `#${tag}` }))),
        this.authorCard(),
        (newer || older) ? this.neighbours(newer, older) : null,
        this.related(item)));
    const update = () => {
      const room = scroller.scrollHeight - scroller.clientHeight;
      bar.style.transform = `scaleX(${room > 0 ? Math.min(1, scroller.scrollTop / room) : 0})`;
    };
    scroller.addEventListener("scroll", update, { passive: true });
    update();
    return { page, dispose: () => scroller.removeEventListener("scroll", update) };
  }

  byline(item) {
    const actions = el("div", { class: "blog-byline-actions" },
      el("button", { type: "button", class: "btn blog-copy", onclick: () => this.copyLink(item) }, icon("copy", "icon-sm"), el("span", { text: "Copy link" })));
    if (!item.seed) {
      const more = el("button", { type: "button", class: "icon-btn blog-more", "aria-label": "Post options", title: "Post options", "aria-haspopup": "menu" }, icon("dots"));
      more.addEventListener("click", () => this.menu.open(more, [
        { label: "Edit", icon: "pencil", onSelect: () => this.onNavigate(`edit/${item.id}`) },
        { separator: true },
        { label: "Delete", icon: "trash", danger: true, onSelect: () => this.remove(item) },
      ]));
      actions.append(more);
    }
    return el("div", { class: "blog-byline" },
      el("span", { class: "mark blog-avatar", "aria-hidden": "true" }),
      el("div", { class: "blog-byline-text" },
        el("strong", { text: item.author }),
        el("span", { text: `${item.status === "draft" ? "Draft" : formatDate(item.date)} · ${item.minutes} min read` })),
      actions);
  }

  authorCard() {
    return el("aside", { class: "blog-author" },
      el("span", { class: "mark mark-lg", "aria-hidden": "true" }),
      el("div", {}, el("strong", { text: AUTHOR.name }), el("p", { text: AUTHOR.role })));
  }

  neighbours(newer, older) {
    const link = (item, label, side) => (item
      ? el("a", { class: `blog-next blog-next-${side}`, href: postHref(item) },
        el("span", { class: "blog-next-label", text: label }), el("span", { class: "blog-next-title", text: item.title }))
      : el("span"));
    return el("nav", { class: "blog-nav", "aria-label": "More posts" }, link(newer, "Newer", "left"), link(older, "Older", "right"));
  }

  related(item) {
    const list = this.store.related(item);
    if (!list.length) return null;
    return el("section", { class: "blog-block blog-related" },
      el("h2", { class: "blog-block-title", text: "Keep reading" }),
      el("div", { class: "blog-grid" }, ...list.map((other) => postCard(other))));
  }

  async copyLink(item) {
    const url = `${location.origin}${location.pathname}${postHref(item)}`;
    try {
      await navigator.clipboard.writeText(url);
      this.onNotice("Link copied.");
    } catch {
      this.onNotice("Could not copy the link.");
    }
  }

  async remove(item) {
    const confirmed = await this.confirm({
      title: "Delete this post?", text: `“${item.title}” will be removed from this browser. This can't be undone.`,
      okLabel: "Delete", danger: true,
    });
    if (!confirmed) return;
    if (this.store.remove(item.id)) {
      this.onNotice("Post deleted.");
      this.onNavigate("");
    } else this.onNotice("Could not delete the post.");
  }
}
