import { logger } from "../../js/core/log.js";

const log = logger("images:state");
const KEY = "deep_agents.apps.images";
const MAX_MESSAGES = 40;

/** Modelos de mentira: `speed` escala a duração, `price` é o custo (US$) de uma imagem de 1 MP em qualidade padrão, `maxTier` é o maior índice de resolução. */
export const MODELS = [
  { id: "lumen-2-pro", name: "Lumen 2 Pro", hint: "Highest fidelity and the closest reading of your prompt. Slower.", speed: 1, price: 0.06, maxTier: 3 },
  { id: "lumen-2-turbo", name: "Lumen 2 Turbo", hint: "Fast drafts, ideal for exploring ideas. Up to 1.5K.", speed: 0.45, price: 0.015, maxTier: 2 },
  { id: "prisma-xl", name: "Prisma XL", hint: "A painterly, illustrative look with rich texture.", speed: 0.8, price: 0.04, maxTier: 3 },
];

export const TIERS = [["512", 512], ["1K", 1024], ["1.5K", 1536], ["2K", 2048]];

export const RATIOS = [
  { id: "1:1", value: 1 }, { id: "4:3", value: 4 / 3 }, { id: "3:2", value: 3 / 2 }, { id: "16:9", value: 16 / 9 }, { id: "21:9", value: 21 / 9 },
  { id: "3:4", value: 3 / 4 }, { id: "2:3", value: 2 / 3 }, { id: "9:16", value: 9 / 16 }, { id: "custom", value: 1, label: "Custom" },
];

export const QUALITIES = {
  draft: { label: "Draft", steps: 14, detail: 0.5, time: 0.5, cost: 0.5, hint: "Quick and rough" },
  standard: { label: "Standard", steps: 28, detail: 1, time: 1, cost: 1, hint: "Balanced" },
  hd: { label: "HD", steps: 40, detail: 1.5, time: 1.6, cost: 1.8, hint: "Finer detail" },
  ultra: { label: "Ultra", steps: 60, detail: 2, time: 2.4, cost: 3, hint: "Maximum detail" },
};

export const STYLES = [
  { id: "none", name: "None", hint: "", swatch: "linear-gradient(135deg, var(--hover), var(--active))" },
  { id: "photo", name: "Photographic", hint: "natural light, shallow depth of field, fine film grain", swatch: "linear-gradient(135deg, #7a8b99, #2b2f36)" },
  { id: "cinematic", name: "Cinematic", hint: "anamorphic framing, teal and orange grade, dramatic light", swatch: "linear-gradient(135deg, #0aa5b8, #ff8a2b)" },
  { id: "anime", name: "Anime", hint: "clean line art, vivid flat colors, luminous sky", swatch: "linear-gradient(135deg, #ff7eb6, #7ee8fa)" },
  { id: "render3d", name: "3D render", hint: "soft studio lighting, glossy materials, subsurface depth", swatch: "linear-gradient(135deg, #a18cd1, #fbc2eb)" },
  { id: "watercolor", name: "Watercolor", hint: "wet-on-wet washes, paper texture, soft bleeding edges", swatch: "linear-gradient(135deg, #f6d365, #fda085)" },
  { id: "neon", name: "Neon", hint: "glowing edges, deep shadows, high contrast", swatch: "linear-gradient(135deg, #f953c6, #1b0b3d)" },
  { id: "minimal", name: "Minimal", hint: "few shapes, generous space, restrained palette", swatch: "linear-gradient(135deg, #e0eafc, #cfdef3)" },
];

export const FORMATS = { png: ["PNG", "image/png"], jpeg: ["JPEG", "image/jpeg"], webp: ["WebP", "image/webp"] };

export const DEFAULT_SYSTEM_PROMPT = "You are an art director. Turn the user's request into a striking, coherent image: "
  + "choose a clear subject, a considered composition and a lighting mood that fits. Never add text or watermarks to the image.";

export const SUGGESTIONS = [
  "A lighthouse on a rocky coast at golden hour, waves crashing",
  "A quiet cabin in a snowy pine forest under the northern lights",
  "A neon-lit cyberpunk street after the rain",
  "A ringed planet rising over a violet nebula",
  "A single giant lotus flower, dewdrops, soft morning light",
  "Endless dunes at dusk with a lone traveler",
];

export const defaults = () => ({
  model: MODELS[0].id, quality: "standard", ratio: "1:1", tier: 1, customW: 1024, customH: 1024, count: 2, style: "none",
  temperature: 0.8, guidance: 7, steps: QUALITIES.standard.steps, randomSeed: true, seed: 20481, negative: "", systemPrompt: DEFAULT_SYSTEM_PROMPT,
  enhance: true, format: "png",
});

export const modelById = (id) => MODELS.find((model) => model.id === id) ?? MODELS[0];
export const styleById = (id) => STYLES.find((style) => style.id === id) ?? STYLES[0];

const snap = (value) => Math.max(64, Math.round(value / 64) * 64);

/** Tamanho em pixels: a área é `tier²` e a proporção vem da escolha (ou dos campos personalizados). */
export function sizeFor({ ratio, tier, customW, customH }) {
  if (ratio === "custom") return { width: customW, height: customH };
  const value = RATIOS.find((item) => item.id === ratio)?.value ?? 1;
  const side = TIERS[tier]?.[1] ?? 1024;
  return { width: snap(Math.sqrt(side * side * value)), height: snap(Math.sqrt((side * side) / value)) };
}

/** Estimativa mostrada antes de gerar: custo (US$), tempo (s) e megapixels. */
export function estimate(config) {
  const { width, height } = sizeFor(config);
  const megapixels = (width * height) / 1e6;
  const model = modelById(config.model);
  const quality = QUALITIES[config.quality] ?? QUALITIES.standard;
  const cost = model.price * Math.max(megapixels, 0.25) * quality.cost * config.count;
  const seconds = Math.min(14, Math.max(2, (1.4 + megapixels * 1.8 + config.steps * 0.045 + config.count * 0.5) * model.speed * (0.6 + quality.time * 0.4)));
  return { width, height, megapixels, cost, seconds };
}

export const money = (value) => (value < 0.01 ? "<$0.01" : `$${value.toFixed(value < 1 ? 3 : 2)}`);

const uid = (prefix) => `${prefix}-${Math.random().toString(36).slice(2, 9)}`;

/** Conversa e configuração do Image Studio, guardadas só neste navegador (as imagens são refeitas a partir da semente). */
export class DraftStore {
  constructor() {
    this.config = defaults();
    this.messages = [];
    this.restore();
  }

  restore() {
    try {
      const saved = JSON.parse(localStorage.getItem(KEY) ?? "null");
      if (!saved || saved.version !== 1) return;
      this.config = { ...defaults(), ...saved.config };
      if (!MODELS.some((model) => model.id === this.config.model)) this.config.model = MODELS[0].id;
      this.messages = (saved.messages ?? []).filter((message) => message && (message.role === "user" || message.images?.length));
    } catch (error) {
      log.error("rascunho não restaurado", error);
    }
  }

  save() {
    try {
      localStorage.setItem(KEY, JSON.stringify({ version: 1, config: this.config, messages: this.messages.slice(-MAX_MESSAGES) }, (key, value) => (key === "fresh" ? undefined : value)));
    } catch (error) {
      log.error("rascunho não salvo", error);
    }
  }

  add(message) {
    const entry = { id: uid("m"), at: Date.now(), ...message };
    this.messages.push(entry);
    return entry;
  }

  remove(id) {
    this.messages = this.messages.filter((message) => message.id !== id);
  }

  removeImage(messageId, imageId) {
    const message = this.messages.find((item) => item.id === messageId);
    if (!message) return;
    message.images = message.images.filter((image) => image.id !== imageId);
    if (!message.images.length) this.remove(messageId);
  }

  clear() {
    this.messages = [];
  }

  resetConfig() {
    this.config = defaults();
  }

  /** Todas as imagens da conversa, na ordem, com a mensagem de origem (para a tela cheia navegar entre elas). */
  gallery() {
    return this.messages.flatMap((message) => (message.images ?? []).map((image) => ({ image, message })));
  }
}
