import { el, icon } from "../../js/ui/dom.js";
import { segmented, toggle } from "../../js/ui/controls.js";
import { logger } from "../../js/core/log.js";
import {
  DEFAULT_SYSTEM_PROMPT, LANGUAGES, LENGTHS, MODELS, TONES, modelById, money, uid,
} from "./state.js";
import { MAX_NOTE, hostOf, knowledgeBases, titleOfNote } from "./sources.js";

const log = logger("content:panel");
const TABS = [["style", "Style"], ["sources", "Sources"], ["advanced", "Advanced"]];
const MAX_NOTES = 5;
const MAX_URLS = 4;

const field = (label, hint, control, side) => el("div", { class: "cp-field" },
  el("div", { class: "cp-label-row" }, el("div", { class: "cp-label", text: label }), side),
  control, hint && el("p", { class: "cp-hint", text: hint }));

const switchRow = (label, hint, control) => el("div", { class: "cp-field" },
  el("div", { class: "cp-switch" }, el("span", { class: "cp-switch-text" }, el("span", { class: "cp-label", text: label }), hint && el("span", { class: "cp-hint", text: hint })), control));

/** Controle deslizante com o valor ao lado e rótulos nas pontas. */
function slider({ label, min, max, step, value, format, onInput, ends }) {
  const readout = el("span", { class: "cp-value", text: format(value) });
  const input = el("input", { type: "range", class: "cp-range", min, max, step, "aria-label": label });
  input.value = value;
  input.addEventListener("input", () => {
    const next = Number(input.value);
    readout.textContent = format(next);
    onInput(next);
  });
  return el("div", { class: "cp-slider" },
    el("div", { class: "cp-range-row" }, input, readout),
    ends && el("div", { class: "cp-ends" }, el("span", { text: ends[0] }), el("span", { text: ends[1] })));
}

/** Painel direito do Content Studio: estilo da escrita, fontes opcionais e ajustes avançados. */
export class Panel {
  constructor({ draft, onChange, onNotice }) {
    Object.assign(this, { draft, onChange, onNotice });
    this.tab = "style";
    this.tabs = el("div", { class: "cp-tabs", role: "tablist" });
    this.body = el("div", { class: "cp-body" });
    this.node = el("aside", { class: "cp-panel", "aria-label": "Writing settings" }, this.tabs, this.body,
      el("div", { class: "cp-foot" },
        el("button", { type: "button", class: "cp-link", onclick: () => this.reset() }, icon("retry", "icon-sm"), el("span", { text: "Reset settings" }))));
    this.draw();
  }

  get config() {
    return this.draft.config;
  }

  commit(patch) {
    Object.assign(this.config, patch);
    this.onChange();
  }

  reset() {
    this.draft.resetConfig();
    this.onChange();
    this.draw();
    this.onNotice("Settings restored to the defaults. Your sources were kept.");
  }

  show(tab) {
    this.tab = tab;
    this.draw();
  }

  /** Desenha de novo (por exemplo, depois de escolher um ponto de partida ou mudar o tom no compositor). */
  draw() {
    try {
      this.tabs.replaceChildren(...TABS.map(([key, text]) => el("button", {
        type: "button", role: "tab", class: "cp-tab", text, "aria-selected": String(key === this.tab), onclick: () => this.show(key),
      })));
      const scroll = this.body.scrollTop;
      this.body.replaceChildren({ style: () => this.styleTab(), sources: () => this.sourcesTab(), advanced: () => this.advancedTab() }[this.tab]());
      this.body.scrollTop = scroll;
    } catch (error) {
      log.error("painel não desenhado", this.tab, error);
    }
  }

  /* ---------- estilo ---------- */

  styleTab() {
    const { config } = this;
    const tones = el("div", { class: "cp-tones", role: "radiogroup", "aria-label": "Tone" }, ...TONES.map((tone) => el("button", {
      type: "button", class: "cp-tone", role: "radio", "aria-checked": String(tone.id === config.tone), onclick: () => { this.commit({ tone: tone.id }); this.draw(); },
    }, el("strong", { text: tone.name }), el("span", { text: tone.hint }))));

    const language = segmented("Language", LANGUAGES.map(([id, name]) => [id, name]), config.language, (value) => this.commit({ language: value }));
    const length = segmented("Length", Object.entries(LENGTHS).map(([key, info]) => [key, info.label]), config.length, (value) => this.commit({ length: value }));

    const audience = el("input", { type: "text", class: "set-input cp-wide", maxlength: 80, placeholder: "e.g. freelance designers", "aria-label": "Audience" });
    audience.value = config.audience;
    audience.addEventListener("input", () => this.commit({ audience: audience.value }));

    const ctaText = el("input", { type: "text", class: "set-input cp-wide", maxlength: 90, placeholder: "Leave empty to let the writer choose", "aria-label": "Call to action text" });
    ctaText.value = config.ctaText;
    ctaText.addEventListener("input", () => this.commit({ ctaText: ctaText.value }));

    const voice = el("textarea", { class: "set-textarea cp-voice", rows: 4, maxlength: 600, "aria-label": "Brand voice", placeholder: "e.g. Warm, a little witty, never salesy. We say “you”, not “users”." });
    voice.value = config.brandVoice;
    voice.addEventListener("input", () => this.commit({ brandVoice: voice.value }));

    return el("div", { class: "cp-section" },
      field("Tone", null, tones),
      field("Language", null, language),
      field("Length", "How many supporting points go into each draft.", length),
      field("Audience", "Who is this for? It adds a line aimed at them.", audience),
      switchRow("Emoji", "Sprinkle a few where they fit the channel.", toggle("Emoji", config.emoji, (value) => this.commit({ emoji: value }))),
      switchRow("Hashtags", "For the channels that use them.", toggle("Hashtags", config.hashtags, (value) => this.commit({ hashtags: value }))),
      el("div", { class: "cp-group" },
        switchRow("Call to action", "Close with a clear next step.", toggle("Call to action", config.cta, (value) => { this.commit({ cta: value }); this.draw(); })),
        config.cta && field("Your call to action", null, ctaText)),
      field("Brand voice", "Standing notes about how your brand sounds. In this preview they are saved but don't change the text.", voice));
  }

  /* ---------- fontes ---------- */

  sourcesTab() {
    const { config } = this;
    const bases = knowledgeBases();
    const toggleBase = (id, on) => {
      const next = new Set(config.sourceKbs);
      if (on) next.add(id); else next.delete(id);
      this.commit({ sourceKbs: [...next] });
    };

    const list = bases.length
      ? el("div", { class: "cp-bases" }, ...bases.map((base) => {
        const ready = base.files.filter((file) => file.status !== "processing").length;
        const input = el("input", { type: "checkbox", class: "cp-check", "aria-label": `Use ${base.name}` });
        input.checked = config.sourceKbs.includes(base.id);
        input.addEventListener("change", () => toggleBase(base.id, input.checked));
        return el("label", { class: "cp-base" }, input,
          el("span", { class: "cp-base-text" }, el("strong", { text: base.name }),
            el("span", { text: `${ready} of ${base.files.length} ${base.files.length === 1 ? "file" : "files"} ready${base.description ? ` · ${base.description}` : ""}` })));
      }))
      : el("div", { class: "cp-empty" }, el("p", { text: "You have no knowledge bases yet." }),
        el("button", { type: "button", class: "cp-link", onclick: () => { location.hash = "knowledge"; } }, icon("database", "icon-sm"), el("span", { text: "Create one in Knowledge" })));

    const noteArea = el("textarea", { class: "set-textarea cp-note", rows: 4, maxlength: MAX_NOTE, "aria-label": "Text to use as a source", placeholder: "Paste an article, a press release, notes from a meeting…" });
    const addNote = () => {
      const text = noteArea.value.trim();
      if (!text) return;
      if (config.notes.length >= MAX_NOTES) return this.onNotice(`Up to ${MAX_NOTES} pasted texts. Remove one first.`);
      this.commit({ notes: [...config.notes, { id: uid("n"), title: titleOfNote(text), text }] });
      this.draw();
    };
    const notes = config.notes.map((note) => el("div", { class: "cp-chip-row" }, icon("pencil", "icon-sm"), el("span", { class: "cp-chip-text", text: note.title }),
      el("button", { type: "button", class: "icon-btn", "aria-label": `Remove ${note.title}`, title: "Remove", onclick: () => { this.commit({ notes: config.notes.filter((item) => item.id !== note.id) }); this.draw(); } }, icon("x", "icon-sm"))));

    const urlInput = el("input", { type: "url", class: "set-input cp-url", placeholder: "https://…", "aria-label": "Link to use as a source" });
    const addUrl = () => {
      const value = urlInput.value.trim();
      if (!value) return;
      if (!/^https?:\/\/\S+\.\S+/i.test(value)) return this.onNotice("Enter a full link, starting with http:// or https://.");
      if (config.urls.length >= MAX_URLS) return this.onNotice(`Up to ${MAX_URLS} links. Remove one first.`);
      this.commit({ urls: [...config.urls, { id: uid("u"), url: value }] });
      this.draw();
    };
    urlInput.addEventListener("keydown", (event) => { if (event.key === "Enter") { event.preventDefault(); addUrl(); } });
    const urls = config.urls.map((link) => el("div", { class: "cp-chip-row" }, icon("globe", "icon-sm"), el("span", { class: "cp-chip-text", text: hostOf(link.url), title: link.url }),
      el("button", { type: "button", class: "icon-btn", "aria-label": `Remove ${hostOf(link.url)}`, title: "Remove", onclick: () => { this.commit({ urls: config.urls.filter((item) => item.id !== link.id) }); this.draw(); } }, icon("x", "icon-sm"))));

    const master = switchRow("Use sources", "Optional. The writer will draw facts from what you attach instead of only from the brief.",
      toggle("Use sources", config.useSources, (value) => { this.commit({ useSources: value }); this.draw(); }));
    const intro = el("p", { class: "cp-preview-note", text: "Preview: sources are matched by file name and the excerpts are simulated. Pasted text is the one thing used for real." });
    if (!config.useSources) return el("div", { class: "cp-section" }, master, intro);

    return el("div", { class: "cp-section" }, master, intro,
      field("Knowledge bases", "Only files that finished processing are used.", list),
      field("Pasted text", null, el("div", { class: "cp-stack" }, ...notes, noteArea,
        el("button", { type: "button", class: "btn cp-add", onclick: addNote }, icon("plus", "icon-sm"), el("span", { text: "Add text" })))),
      field("Links", "In the preview the page is not opened.", el("div", { class: "cp-stack" }, ...urls,
        el("div", { class: "cp-url-row" }, urlInput, el("button", { type: "button", class: "btn", onclick: addUrl }, el("span", { text: "Add" }))))),
      field("How closely to follow them", null, segmented("Grounding", [["blend", "Blend with the brief"], ["strict", "Stick to sources"]], config.grounding, (value) => this.commit({ grounding: value }))),
      switchRow("Mention the sources", "End the post with a “Source:” line.", toggle("Mention the sources", config.cite, (value) => this.commit({ cite: value }))));
  }

  /* ---------- avançado ---------- */

  advancedTab() {
    const { config } = this;
    const models = el("div", { class: "cp-models", role: "radiogroup", "aria-label": "Model" }, ...MODELS.map((model) => el("button", {
      type: "button", class: "cp-model", role: "radio", "aria-checked": String(model.id === config.model), onclick: () => { this.commit({ model: model.id }); this.draw(); },
    }, el("span", { class: "cp-model-top" }, el("strong", { text: model.name }), el("span", { class: "cp-model-price", text: `${money(model.price)} / 1K tokens` })),
    el("span", { class: "cp-model-hint", text: model.hint }))));

    const variants = segmented("Variations per channel", [1, 2, 3].map((n) => [String(n), String(n)]), String(config.variants), (value) => this.commit({ variants: Number(value) }));

    const avoid = el("input", { type: "text", class: "set-input cp-wide", maxlength: 120, placeholder: "e.g. cheap, revolutionary", "aria-label": "Words to avoid" });
    avoid.value = config.avoid;
    avoid.addEventListener("input", () => this.commit({ avoid: avoid.value }));

    const system = el("textarea", { class: "set-textarea cp-system", rows: 8, "aria-label": "System prompt", spellcheck: "false" });
    system.value = config.systemPrompt;
    system.addEventListener("input", () => this.commit({ systemPrompt: system.value }));

    return el("div", { class: "cp-section" },
      field("Model", `${modelById(config.model).name} is selected. It changes the time and cost estimate.`, models),
      field("Variations per channel", "Each channel gets this many versions to choose from (A, B, C).", variants),
      field("Creativity", "Low values stay with the safest wording; high values try bolder openings.",
        slider({ label: "Creativity", min: 0, max: 1, step: 0.05, value: config.creativity, format: (v) => v.toFixed(2), onInput: (v) => this.commit({ creativity: v }), ends: ["Safe", "Adventurous"] })),
      field("Words to avoid", "Comma separated. Lines that use them are left out.", avoid),
      field("System prompt", "Standing instructions for the editor. In this preview it is saved but doesn't change the text.", system,
        el("button", { type: "button", class: "cp-link", text: "Reset", onclick: () => { system.value = DEFAULT_SYSTEM_PROMPT; this.commit({ systemPrompt: DEFAULT_SYSTEM_PROMPT }); } })));
  }
}
