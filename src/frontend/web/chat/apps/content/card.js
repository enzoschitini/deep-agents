import { el, icon } from "../../js/ui/dom.js";
import { compose, interpret, passageOf } from "./compose.js";
import { LANGUAGES, PLATFORMS, platformById, toneById } from "./state.js";

const MAX_VERSIONS = 12;
const INLINE = /(#[\p{L}\p{N}_]+|\*\*[^*]+\*\*)/gu;

const tool = (name, label, onclick) => el("button", { type: "button", class: "cf-tool", "aria-label": label, title: label, onclick }, icon(name, "icon-sm"));

/** Texto com #hashtags destacadas e **negrito**. */
function inline(parent, line) {
  for (const piece of line.split(INLINE)) {
    if (!piece) continue;
    if (piece.startsWith("#") && piece.length > 1) parent.append(el("span", { class: "cf-tag", text: piece }));
    else if (piece.startsWith("**")) parent.append(el("strong", { text: piece.slice(2, -2) }));
    else parent.append(piece);
  }
  return parent;
}

/** Desenha o texto em parágrafos, listas e título (o suficiente para blog, e-mail e legendas). */
function richText(text) {
  const root = el("div", { class: "cf-text" });
  for (const block of text.split(/\n{2,}/)) {
    const lines = block.split("\n");
    if (block.startsWith("# ")) root.append(inline(el("h4", { class: "cf-title" }), block.slice(2)));
    else if (lines.every((line) => line.startsWith("- "))) root.append(el("ul", { class: "cf-list" }, ...lines.map((line) => inline(el("li"), line.slice(2)))));
    else root.append(inline(el("p", { class: "cf-p" }), block));
  }
  return root;
}

/**
 * Um rascunho: um canal, com variações (A/B/C) e versões (cada ajuste vira uma versão nova, sem perder as anteriores).
 * Os ajustes são feitos aqui mesmo; gerar de novo (transformar em outro canal) fica com a tela de trabalho.
 */
export class DraftCard {
  constructor({ batch, draft, onChange, onCopy, onRepurpose, onRemove }) {
    Object.assign(this, { batch, draft, onChange, onCopy, onRepurpose, onRemove });
    this.editing = false;
    this.repurposing = false;
    this.note = "";
    this.node = el("article", { class: "cf-card", "data-id": draft.id });
    this.render();
  }

  get variant() {
    return this.draft.variants[this.draft.active];
  }

  get spec() {
    return this.variant.versions[this.variant.at];
  }

  /** Aplica uma mudança à versão atual, criando a seguinte (o que vinha depois, se estava no passado, é descartado). */
  push(patch, label) {
    const { manual, ...base } = this.spec;
    const variant = this.variant;
    const versions = [...variant.versions.slice(0, variant.at + 1), { ...base, ...patch, label }];
    variant.versions = versions.slice(-MAX_VERSIONS);
    variant.at = variant.versions.length - 1;
    this.note = manual != null ? "Refining rewrites the text; your edit stays in the version history." : "";
    this.onChange();
    this.render();
  }

  go(patch, label) {
    if (this.editing) return;
    this.push(patch, label);
  }

  ask(text) {
    const { patch, applied } = interpret(text, this.spec);
    this.push(patch, applied.join(" + "));
  }

  pick(index) {
    this.draft.active = index;
    this.editing = false;
    this.note = "";
    this.onChange();
    this.render();
  }

  travel(step) {
    const variant = this.variant;
    variant.at = Math.min(variant.versions.length - 1, Math.max(0, variant.at + step));
    this.editing = false;
    this.note = "";
    this.onChange();
    this.render();
  }

  render() {
    const focused = this.node.contains(document.activeElement) ? document.activeElement.dataset?.key : null;
    const platform = platformById(this.draft.platform);
    const spec = this.spec;
    const out = compose(this.batch, this.draft.platform, spec);
    this.out = out;

    const dot = el("span", { class: "cf-dot" });
    dot.style.background = platform.color;
    const counter = el("span", { class: out.over ? "cf-count is-over" : "cf-count", title: platform.id === "x" ? "Longest post / limit" : platform.id === "ad" ? "Headline + description / suggested size" : "Characters / suggested size", text: `${out.size} / ${platform.limit}` });
    const variants = this.draft.variants.length > 1 && el("div", { class: "cf-variants", role: "tablist", "aria-label": "Variations" },
      ...this.draft.variants.map((_, index) => el("button", {
        type: "button", role: "tab", class: "cf-variant", "data-key": `variant-${index}`, text: String.fromCharCode(65 + index),
        "aria-selected": String(index === this.draft.active), title: `Variation ${String.fromCharCode(65 + index)}`, onclick: () => this.pick(index),
      })));
    const versions = this.variant.versions;
    const history = versions.length > 1 && el("div", { class: "cf-history", title: spec.label },
      el("button", { type: "button", class: "cf-step cf-step-back", "aria-label": "Previous version", "data-key": "prev", disabled: this.variant.at === 0, onclick: () => this.travel(-1) }, icon("chevron", "icon-sm")),
      el("span", { class: "cf-version", text: `v${this.variant.at + 1}/${versions.length}` }),
      el("button", { type: "button", class: "cf-step cf-step-next", "aria-label": "Next version", "data-key": "next", disabled: this.variant.at === versions.length - 1, onclick: () => this.travel(1) }, icon("chevron", "icon-sm")));

    this.node.replaceChildren(...[
      el("header", { class: "cf-head" }, dot, el("strong", { class: "cf-name", text: platform.name }), el("span", { class: "cf-spacer" }), variants, history, counter),
      this.editing ? this.editor(out) : this.body(out),
      el("p", { class: "cf-meta" }, el("span", { text: out.angle }), spec.label && el("span", { class: "cf-label", text: spec.label }), this.note && el("span", { class: "cf-note", text: this.note })),
      this.sources(spec),
      !this.editing && this.refine(spec),
      el("footer", { class: "cf-foot" },
        !this.editing && el("form", { class: "cf-ask", onsubmit: (event) => { event.preventDefault(); const input = event.target.elements.ask; if (input.value.trim()) this.ask(input.value); } },
          el("input", { class: "cf-ask-input", name: "ask", type: "text", maxlength: 200, autocomplete: "off", placeholder: "Ask for a change: “shorter, no emoji”…", "aria-label": "Ask for a change", "data-key": "ask" }),
          el("button", { type: "submit", class: "cf-ask-go", "aria-label": "Apply", title: "Apply" }, icon("wand", "icon-sm"))),
        el("span", { class: "cf-tools" },
          tool("copy", "Copy text", () => this.onCopy(out.text)),
          tool("pencil", this.editing ? "Cancel editing" : "Edit by hand", () => { this.editing = !this.editing; this.render(); }),
          tool("shuffle", "Turn into another channel", () => { this.repurposing = !this.repurposing; this.render(); }),
          tool("trash", "Remove this draft", () => this.onRemove()))),
      this.repurposing && this.repurpose()].filter(Boolean));
    if (focused) this.node.querySelector(`[data-key="${focused}"]`)?.focus({ preventScroll: true });
  }

  body(out) {
    if (this.draft.platform === "x" && out.parts.length > 1) {
      return el("div", { class: "cf-thread" }, ...out.parts.map((part) => el("div", { class: part.length > 280 ? "cf-post is-over" : "cf-post" }, inline(el("p", { class: "cf-p" }), part), el("span", { class: "cf-post-count", text: `${part.length}/280` }))));
    }
    return el("div", { class: "cf-body" }, richText(out.text));
  }

  editor(out) {
    const area = el("textarea", { class: "set-textarea cf-edit", rows: 10, "aria-label": "Edit the text", spellcheck: "true" });
    area.value = out.text;
    return el("div", { class: "cf-editor" }, area, el("div", { class: "cf-editor-row" },
      el("span", { class: "cf-hint", text: "Your edit becomes a new version. The earlier ones are kept." }),
      el("button", { type: "button", class: "btn", text: "Cancel", onclick: () => { this.editing = false; this.render(); } }),
      el("button", { type: "button", class: "btn btn-primary", text: "Save", onclick: () => {
        const text = area.value.trim();
        this.editing = false;
        if (!text || text === out.text) return this.render();
        this.push({ manual: text }, "Edited by hand");
      } })));
  }

  chip(label, key, onclick, { active = false, title } = {}) {
    return el("button", { type: "button", class: "cf-chip", "data-key": key, text: label, "aria-pressed": String(active), title, onclick });
  }

  refine(spec) {
    const shift = spec.shift ?? 0;
    const tones = [["friendly", "Friendlier"], ["professional", "More formal"], ["playful", "Playful"], ["bold", "Bolder"]].filter(([id]) => id !== spec.tone);
    return el("div", { class: "cf-refine", role: "group", "aria-label": "Quick changes" },
      this.chip("Shorter", "shorter", () => this.go({ shift: shift - 1 }, "Shorter")),
      this.chip("Longer", "longer", () => this.go({ shift: shift + 1 }, "Longer")),
      ...tones.slice(0, 3).map(([id, label]) => this.chip(label, `tone-${id}`, () => this.go({ tone: id }, label), { title: `${toneById(id).name} voice` })),
      this.chip(spec.emoji ? "No emoji" : "Add emoji", "emoji", () => this.go({ emoji: !spec.emoji }, spec.emoji ? "No emoji" : "With emoji")),
      this.chip(spec.cta ? "No CTA" : "Add CTA", "cta", () => this.go({ cta: !spec.cta }, spec.cta ? "No call to action" : "With call to action")),
      this.chip("New take", "reseed", () => this.go({ seed: (spec.seed + 7919) >>> 0 }, "New take")),
      el("span", { class: "cf-langs", role: "group", "aria-label": "Translate" },
        ...LANGUAGES.map(([id, name, short]) => this.chip(short, `lang-${id}`, () => spec.language !== id && this.go({ language: id }, `Translated to ${name}`), { active: spec.language === id, title: `Write in ${name}` }))));
  }

  repurpose() {
    return el("div", { class: "cf-repurpose" },
      el("span", { class: "cf-hint", text: "Turn this draft into:" }),
      ...PLATFORMS.filter((item) => item.id !== this.draft.platform).map((item) => {
        const dot = el("span", { class: "cf-dot" });
        dot.style.background = item.color;
        return el("button", { type: "button", class: "cf-chip", "data-key": `to-${item.id}`, onclick: () => { this.repurposing = false; this.onRepurpose(item.id); } }, dot, el("span", { text: item.short }));
      }));
  }

  sources(spec) {
    const list = this.batch.sources ?? [];
    if (!list.length || spec.manual != null) return null;
    return el("details", { class: "cf-sources" },
      el("summary", {}, icon("database", "icon-sm"), el("span", { text: `Sources used (${list.length})` })),
      el("ul", { class: "cf-source-list" }, ...list.map((source) => el("li", { class: "cf-source" },
        el("span", { class: "cf-source-top" }, icon(source.kind === "file" ? "file" : source.kind === "note" ? "pencil" : "globe", "icon-sm"),
          el("strong", { text: source.name }), source.base && el("span", { class: "cf-source-base", text: source.base })),
        el("span", { class: "cf-excerpt", text: `“${passageOf(source, spec.language)}”` }),
        el("span", { class: "cf-source-tag", text: source.kind === "note" ? "From your note" : "Simulated excerpt: the preview doesn't read your files" })))));
  }
}
