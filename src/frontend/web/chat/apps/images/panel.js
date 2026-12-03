import { el, icon } from "../../js/ui/dom.js";
import { segmented, toggle } from "../../js/ui/controls.js";
import { logger } from "../../js/core/log.js";
import {
  DEFAULT_SYSTEM_PROMPT, FORMATS, MODELS, QUALITIES, RATIOS, STYLES, TIERS, estimate, modelById, money,
} from "./state.js";

const log = logger("images:panel");
const TABS = [["image", "Image"], ["model", "Model"], ["prompts", "Prompts"]];
const AVOID = ["blurry", "text", "watermark", "extra fingers", "low contrast", "oversaturated"];

const field = (label, hint, control, side) => el("div", { class: "ip-field" },
  el("div", { class: "ip-label-row" }, el("div", { class: "ip-label", text: label }), side),
  control, hint && el("p", { class: "ip-hint", text: hint }));

/** Controle deslizante com o valor ao lado e rótulos nas pontas. */
function slider({ label, min, max, step, value, format, onInput, ends }) {
  const readout = el("span", { class: "ip-value", text: format(value) });
  const input = el("input", { type: "range", class: "ip-range", min, max, step, "aria-label": label });
  input.value = value;
  input.addEventListener("input", () => {
    const next = Number(input.value);
    readout.textContent = format(next);
    onInput(next);
  });
  return el("div", { class: "ip-slider" },
    el("div", { class: "ip-range-row" }, input, readout),
    ends && el("div", { class: "ip-ends" }, el("span", { text: ends[0] }), el("span", { text: ends[1] })));
}

/** Painel direito do Image Studio: tamanho e estilo, modelo e qualidade, e os textos que guiam o modelo. */
export class Panel {
  constructor({ draft, onChange, onNotice }) {
    Object.assign(this, { draft, onChange, onNotice });
    this.tab = "image";
    this.tabs = el("div", { class: "ip-tabs", role: "tablist" });
    this.body = el("div", { class: "ip-body" });
    this.node = el("aside", { class: "ip-panel", "aria-label": "Image settings" }, this.tabs, this.body,
      el("div", { class: "ip-foot" },
        el("button", { type: "button", class: "ip-link", onclick: () => this.reset() }, icon("retry", "icon-sm"), el("span", { text: "Reset settings" }))));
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
    this.onNotice("Settings restored to the defaults.");
  }

  show(tab) {
    this.tab = tab;
    this.draw();
  }

  /** Desenha de novo (por exemplo, depois de "Reutilizar configurações" na conversa). */
  draw() {
    try {
      this.tabs.replaceChildren(...TABS.map(([key, text]) => el("button", {
        type: "button", role: "tab", class: "ip-tab", text, "aria-selected": String(key === this.tab), onclick: () => this.show(key),
      })));
      const scroll = this.body.scrollTop;
      this.body.replaceChildren({ image: () => this.imageTab(), model: () => this.modelTab(), prompts: () => this.promptsTab() }[this.tab]());
      this.body.scrollTop = scroll;
    } catch (error) {
      log.error("painel não desenhado", this.tab, error);
    }
  }

  /* ---------- imagem ---------- */

  imageTab() {
    const { config } = this;
    const model = modelById(config.model);
    const readout = el("p", { class: "ip-size" });
    const refresh = () => {
      const { width, height, megapixels } = estimate(config);
      readout.replaceChildren(el("strong", { text: `${width} × ${height} px` }), el("span", { text: ` · ${megapixels.toFixed(2)} MP` }));
    };
    refresh();

    const ratios = el("div", { class: "ip-ratios", role: "radiogroup", "aria-label": "Aspect ratio" }, ...RATIOS.map((ratio) => {
      const wide = ratio.value >= 1;
      const shape = el("span", { class: "ip-ratio-shape" });
      shape.style.cssText = `width:${wide ? 26 : 26 * ratio.value}px;height:${wide ? 26 / ratio.value : 26}px`;
      if (ratio.id === "custom") shape.classList.add("is-dashed");
      return el("button", {
        type: "button", class: "ip-ratio", role: "radio", "aria-checked": String(ratio.id === config.ratio), title: ratio.label ?? ratio.id,
        onclick: () => { this.commit({ ratio: ratio.id }); this.draw(); },
      }, shape, el("span", { text: ratio.label ?? ratio.id }));
    }));

    const tiers = segmented("Resolution", TIERS.map(([label], index) => [String(index), label]), String(config.tier), (value) => { this.commit({ tier: Number(value) }); refresh(); });
    tiers.querySelectorAll("button").forEach((button, index) => { button.disabled = index > model.maxTier; });

    const dimension = (key, label) => {
      const input = el("input", { type: "number", class: "set-input ip-dim", min: 256, max: 4096, step: 64, "aria-label": label });
      input.value = config[key];
      input.addEventListener("change", () => {
        const value = Math.min(4096, Math.max(256, Math.round((Number(input.value) || 1024) / 64) * 64));
        input.value = value;
        this.commit({ [key]: value });
        refresh();
      });
      return el("label", { class: "ip-dim-label" }, el("span", { text: label }), input);
    };

    const count = segmented("Images per prompt", [1, 2, 3, 4].map((n) => [String(n), String(n)]), String(config.count), (value) => { this.commit({ count: Number(value) }); });

    const styles = el("div", { class: "ip-styles", role: "radiogroup", "aria-label": "Style" }, ...STYLES.map((style) => {
      const swatch = el("span", { class: "ip-swatch" });
      swatch.style.background = style.swatch;
      return el("button", {
        type: "button", class: "ip-style", role: "radio", "aria-checked": String(style.id === config.style), title: style.hint || "No style applied",
        onclick: () => { this.commit({ style: style.id }); this.draw(); },
      }, swatch, el("span", { text: style.name }));
    }));

    const format = el("select", { class: "set-select ip-wide", "aria-label": "Download format" },
      ...Object.entries(FORMATS).map(([key, [label]]) => el("option", { value: key, text: label })));
    format.value = config.format;
    format.addEventListener("change", () => this.commit({ format: format.value }));

    return el("div", { class: "ip-section" },
      field("Aspect ratio", null, ratios),
      config.ratio === "custom"
        ? el("div", { class: "ip-dims" }, dimension("customW", "Width"), el("span", { class: "ip-x", text: "×" }), dimension("customH", "Height"))
        : field("Resolution", `${model.name} goes up to ${TIERS[model.maxTier][0]}.`, tiers),
      readout,
      field("Images per prompt", null, count),
      field("Style", "Adds a look to the picture. With prompt enhancement on, the model also describes it.", styles),
      field("Download format", "Files are saved at the size shown above.", format));
  }

  /* ---------- modelo ---------- */

  modelTab() {
    const { config } = this;
    const models = el("div", { class: "ip-models", role: "radiogroup", "aria-label": "Model" }, ...MODELS.map((model) => el("button", {
      type: "button", class: "ip-model", role: "radio", "aria-checked": String(model.id === config.model),
      onclick: () => this.pickModel(model),
    },
    el("span", { class: "ip-model-top" }, el("strong", { text: model.name }), el("span", { class: "ip-model-price", text: `from ${money(model.price)}` })),
    el("span", { class: "ip-model-hint", text: model.hint }))));

    const quality = segmented("Quality", Object.entries(QUALITIES).map(([key, info]) => [key, info.label]), config.quality, (value) => {
      this.commit({ quality: value, steps: QUALITIES[value].steps });
      this.draw();
    });

    const seed = el("input", { type: "number", class: "set-input ip-seed", min: 0, max: 2147483647, "aria-label": "Seed", disabled: config.randomSeed });
    seed.value = config.seed;
    seed.addEventListener("change", () => {
      const value = Math.min(2147483647, Math.max(0, Math.round(Number(seed.value) || 0)));
      seed.value = value;
      this.commit({ seed: value });
    });
    const dice = el("button", {
      type: "button", class: "icon-btn ip-dice", "aria-label": "New random seed", title: "New random seed", disabled: config.randomSeed,
      onclick: () => { const value = Math.floor(Math.random() * 1e9); seed.value = value; this.commit({ seed: value }); },
    }, icon("shuffle", "icon-sm"));
    const lock = toggle("Random seed", config.randomSeed, (value) => { this.commit({ randomSeed: value }); this.draw(); });

    return el("div", { class: "ip-section" },
      field("Model", null, models),
      field("Quality", `${QUALITIES[config.quality].hint} · more detail takes longer and costs more.`, quality),
      field("Temperature", "How adventurous the model is. Low values stay close to the usual look; high values take risks.",
        slider({ label: "Temperature", min: 0, max: 1.5, step: 0.05, value: config.temperature, format: (v) => v.toFixed(2), onInput: (v) => this.commit({ temperature: v }), ends: ["Precise", "Wild"] })),
      field("Guidance scale", "How strictly the image follows your prompt.",
        slider({ label: "Guidance scale", min: 1, max: 20, step: 0.5, value: config.guidance, format: (v) => v.toFixed(1), onInput: (v) => this.commit({ guidance: v }), ends: ["Loose", "Strict"] })),
      field("Steps", "More steps refine the result, with diminishing returns.",
        slider({ label: "Steps", min: 10, max: 80, step: 2, value: config.steps, format: (v) => String(v), onInput: (v) => this.commit({ steps: v }) })),
      field("Seed", "Use the same seed with the same prompt to get the same image.",
        el("div", {}, el("div", { class: "ip-switch" }, el("span", { text: "Random for every image" }), lock), el("div", { class: "ip-seed-row" }, seed, dice))));
  }

  pickModel(model) {
    const patch = { model: model.id };
    if (this.config.tier > model.maxTier) {
      patch.tier = model.maxTier;
      this.onNotice(`${model.name} goes up to ${TIERS[model.maxTier][0]}: the resolution was lowered.`);
    }
    this.commit(patch);
    this.draw();
  }

  /* ---------- prompts ---------- */

  promptsTab() {
    const { config } = this;
    const system = el("textarea", { class: "set-textarea ip-system", rows: 8, "aria-label": "System prompt", spellcheck: "false" });
    system.value = config.systemPrompt;
    system.addEventListener("input", () => this.commit({ systemPrompt: system.value }));

    const negative = el("textarea", { class: "set-textarea ip-negative", rows: 3, "aria-label": "Negative prompt", placeholder: "blurry, text, watermark…" });
    negative.value = config.negative;
    negative.addEventListener("input", () => this.commit({ negative: negative.value }));
    const chips = el("div", { class: "ip-chips" }, ...AVOID.map((word) => el("button", {
      type: "button", class: "ip-chip", text: `+ ${word}`,
      onclick: () => {
        const have = negative.value.split(",").map((part) => part.trim().toLowerCase());
        if (have.includes(word)) return;
        negative.value = [negative.value.trim().replace(/,$/, ""), word].filter(Boolean).join(", ");
        this.commit({ negative: negative.value });
      },
    })));

    return el("div", { class: "ip-section" },
      field("System prompt", "Standing instructions for the art director: they apply to every image you ask for.", system,
        el("button", { type: "button", class: "ip-link", text: "Reset", onclick: () => { system.value = DEFAULT_SYSTEM_PROMPT; this.commit({ systemPrompt: DEFAULT_SYSTEM_PROMPT }); } })),
      field("Negative prompt", "Things to keep out of the picture.", el("div", {}, negative, chips),
        el("button", { type: "button", class: "ip-link", text: "Clear", onclick: () => { negative.value = ""; this.commit({ negative: "" }); } })),
      el("div", { class: "ip-field" },
        el("div", { class: "ip-switch" },
          el("span", { class: "ip-switch-text" }, el("span", { class: "ip-label", text: "Enhance my prompt" }), el("span", { class: "ip-hint", text: "The model rewrites a short prompt into a richer one before painting." })),
          toggle("Enhance my prompt", config.enhance, (value) => this.commit({ enhance: value })))));
  }
}
