import { el, icon } from "../js/ui/dom.js";
import { baseBadge, baseColor } from "./files.js";

const block = (title, ...children) => el("section", { class: "kb-about-block" },
  el("h2", { class: "kb-block-title", text: title }), ...children);

/** Página de uma base padrão: contexto, conteúdo e perguntas de exemplo; `onAsk(pergunta)` leva a pergunta ao chat. */
export function defaultBasePage(base, onAsk) {
  const hero = el("div", { class: "kb-hero" },
    baseBadge(base, true),
    el("div", { class: "kb-hero-text" },
      el("h1", { text: base.name }),
      el("p", { class: "kb-summary", text: `Default knowledge base, read-only · ${base.coverage}` })),
    el("button", { type: "button", class: "btn btn-primary kb-add", onclick: () => onAsk("") },
      el("span", { text: "Chat with this base" })));
  hero.style.setProperty("--kb-color", baseColor(base));

  const questions = base.questions.map((group) => el("div", { class: "kb-ask-group" },
    el("h3", { text: group.title }),
    ...group.items.map((question) => el("button", { type: "button", class: "kb-ask", onclick: () => onAsk(question) },
      el("span", { text: question }), icon("chevron", "icon-sm kb-ask-icon")))));

  return [
    hero,
    el("div", { class: "kb-about" },
      block("About this base", ...base.about.map((text) => el("p", { text }))),
      block("What you can find", el("ul", { class: "kb-topics" }, ...base.topics.map((topic) =>
        el("li", {}, el("strong", { text: topic.title }), el("span", { text: topic.text }))))),
      block("Try asking", el("p", { class: "kb-hint", text: "Click a question to put it in the chat with this base turned on. Nothing is sent until you press Enter." }),
        el("div", { class: "kb-ask-grid" }, ...questions)),
      block("Getting better answers", el("ul", { class: "kb-tips" }, ...base.tips.map((tip) => el("li", { text: tip })))),
      block("Catalogs included", el("ul", { class: "kb-docs" }, ...base.documents.map((name) =>
        el("li", {}, icon("file", "icon-sm"), el("span", { text: name })))))),
  ];
}
