import { logger } from "../js/core/log.js";
import { el, icon } from "../js/ui/dom.js";
import { Markdown } from "../js/ui/markdown.js";
import { CATEGORIES } from "./data.js";
import { dot, postCard } from "./cards.js";
import { categoryOf, imageLabel, imageUrl, readMinutes } from "./store.js";

const log = logger("blog:compose");
const TITLE_MAX = 120;
const EXCERPT_MAX = 220;
const FALLBACK_IMAGES = [
  "collage_classico_di_paesaggi_e_statue_antiche.png", "dante_e_virgilio_nella_nebbia.png", "la_morte_di_socrate.jpeg",
  "occhio_tra_i_fiori_ricamati.png", "ritratto_sommerso_tra_ricci_e_bolle.png", "volto_con_gigli_e_capelli_dorati.jpeg",
];

/** Editor de posts: título, categoria, capa (entre as imagens da pasta `image/`), resumo, texto em Markdown e prévia ao vivo. */
export class Composer {
  constructor({ store, loadImages, onNotice, onNavigate }) {
    Object.assign(this, { store, loadImages, onNotice, onNavigate });
    this.markdown = new Markdown();
  }

  /** `post` é o post do usuário a editar, ou null para um novo. */
  page(post) {
    const state = {
      title: post?.title ?? "", excerpt: post?.excerpt ?? "", body: post?.body ?? "", tags: (post?.tags ?? []).join(", "),
      category: post?.category ?? CATEGORIES[0].id, image: post?.image ?? FALLBACK_IMAGES[0], position: post?.position ?? "50% 50%",
    };
    const preview = el("div", { class: "blog-compose-preview" });
    const bodyPreview = el("div", { class: "answer blog-prose blog-compose-body", hidden: true });
    const errors = el("p", { class: "blog-field-error", role: "alert", hidden: true });
    const pickerBox = el("div", { class: "blog-picker" });

    const redraw = () => {
      const category = categoryOf(state.category);
      preview.replaceChildren(postCard({
        ...state, id: "preview", slug: "", status: "published", category: category.id,
        title: state.title.trim() || "Your title appears here",
        excerpt: state.excerpt.trim() || "A short summary that shows on the card and under the title.",
        minutes: readMinutes(`${state.excerpt} ${state.body}`), date: new Date().toISOString().slice(0, 10),
        tags: this.tagList(state.tags),
      }));
      preview.firstChild.removeAttribute("href");
      preview.firstChild.setAttribute("tabindex", "-1");
    };
    const field = (label, control, hint) => el("label", { class: "blog-field" },
      el("span", { class: "blog-label", text: label }), control, hint ? el("span", { class: "blog-hint", text: hint }) : null);
    const bind = (control, key) => {
      control.addEventListener("input", () => { state[key] = control.value; redraw(); });
      return control;
    };

    const title = bind(el("input", { class: "blog-input", type: "text", maxlength: String(TITLE_MAX), value: state.title, placeholder: "A clear, specific title" }), "title");
    const excerpt = bind(el("textarea", { class: "blog-input blog-textarea-sm", maxlength: String(EXCERPT_MAX), rows: "2", placeholder: "One or two sentences" }), "excerpt");
    excerpt.value = state.excerpt;
    const tags = bind(el("input", { class: "blog-input", type: "text", value: state.tags, placeholder: "mcp, agents, tutorial" }), "tags");
    const body = bind(el("textarea", { class: "blog-input blog-textarea", rows: "14", placeholder: "Write in Markdown: ## headings, lists, `code`, > quotes…" }), "body");
    body.value = state.body;

    const categories = el("div", { class: "blog-choices", role: "radiogroup", "aria-label": "Category" });
    const drawCategories = () => categories.replaceChildren(...CATEGORIES.map((item) => {
      const active = item.id === state.category;
      return el("button", {
        type: "button", class: active ? "blog-choice active" : "blog-choice", role: "radio", "aria-checked": String(active),
        onclick: () => { state.category = item.id; drawCategories(); redraw(); },
      }, dot(item.color), el("span", { text: item.name }));
    }));
    drawCategories();

    const drawPicker = (names) => pickerBox.replaceChildren(...names.map((name) => {
      const active = name === state.image;
      const thumb = el("button", {
        type: "button", class: active ? "blog-thumb active" : "blog-thumb", title: imageLabel(name), "aria-pressed": String(active),
        onclick: () => { state.image = name; drawPicker(names); redraw(); },
      }, el("img", { src: imageUrl(name), alt: imageLabel(name), loading: "lazy", decoding: "async" }));
      return thumb;
    }));
    drawPicker(FALLBACK_IMAGES);
    this.loadImages().then((names) => {
      if (!names.length) return;
      if (!names.includes(state.image)) state.image = names[0];
      drawPicker(names);
      redraw();
    }).catch((error) => log.error("imagens não carregadas", error));

    const toggle = el("button", { type: "button", class: "btn blog-toggle", text: "Preview text" });
    toggle.addEventListener("click", () => {
      const showing = bodyPreview.hidden;
      bodyPreview.hidden = !showing;
      body.hidden = showing;
      toggle.textContent = showing ? "Back to editing" : "Preview text";
      if (showing) bodyPreview.replaceChildren(this.markdown.render(state.body || "*Nothing written yet.*"));
    });

    const publish = (status) => {
      const problem = this.problem(state);
      errors.hidden = !problem;
      errors.textContent = problem;
      if (problem) return;
      const saved = this.store.upsert({
        title: state.title.trim(), excerpt: state.excerpt.trim(), body: state.body, category: state.category,
        image: state.image, position: state.position, tags: this.tagList(state.tags), status,
      }, post?.id);
      if (!saved) return this.onNotice("Could not save the post: the browser storage is full or blocked.");
      this.onNotice(status === "published" ? "Post published." : "Draft saved.");
      this.onNavigate(status === "published" ? saved.slug : "");
    };

    redraw();
    return el("div", { class: "blog-page" },
      el("header", { class: "blog-top" },
        el("a", { class: "blog-back", href: post ? `#blog/${post.slug}` : "#blog" }, icon("chevron", "icon-sm blog-back-icon"), el("span", { text: post ? "Back to the post" : "Blog" }))),
      el("div", { class: "blog-compose" },
        el("div", { class: "blog-compose-main" },
          el("p", { class: "blog-eyebrow", text: post ? "Edit post" : "New post" }),
          el("h1", { class: "blog-compose-title", text: post ? "Edit your post" : "Write a post" }),
          el("div", { class: "blog-form" },
            field("Title", title),
            field("Category", categories),
            field("Cover image", pickerBox, "Pictures come from the image folder of the project: add files there and they show up here."),
            field("Summary", excerpt, `Up to ${EXCERPT_MAX} characters.`),
            field("Tags", tags, "Separated by commas."),
            el("div", { class: "blog-field" },
              el("div", { class: "blog-field-row" }, el("span", { class: "blog-label", text: "Text" }), toggle),
              body, bodyPreview),
            errors,
            el("div", { class: "blog-form-actions" },
              el("a", { class: "btn", href: post ? `#blog/${post.slug}` : "#blog", text: "Cancel" }),
              el("button", { type: "button", class: "btn", text: "Save as draft", onclick: () => publish("draft") }),
              el("button", { type: "button", class: "btn btn-primary", text: "Publish", onclick: () => publish("published") })))),
        el("aside", { class: "blog-compose-side" },
          el("p", { class: "blog-label", text: "Card preview" }), preview)));
  }

  tagList(text) {
    return [...new Set(text.split(",").map((tag) => tag.trim().toLowerCase().replace(/^#/, "").replace(/\s+/g, "-")).filter(Boolean))].slice(0, 6);
  }

  problem(state) {
    if (state.title.trim().length < 4) return "Give the post a title (at least 4 characters).";
    if (!state.excerpt.trim()) return "Write a short summary: it shows on the card.";
    if (!state.body.trim()) return "The post has no text yet.";
    return "";
  }
}
