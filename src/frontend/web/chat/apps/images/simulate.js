import { QUALITIES, estimate, modelById, styleById } from "./state.js";
import { themeOf } from "./art.js";

export const PHASES = ["Reading your prompt", "Composing the scene", "Mixing the colors", "Painting the details", "Polishing the light"];

const abortError = () => new DOMException("Generation stopped.", "AbortError");
const randomSeed = () => Math.floor(Math.random() * 2 ** 31);
const uid = () => `i-${Math.random().toString(36).slice(2, 9)}`;

/** O prompt que "o modelo" realmente usa: o seu, enriquecido com o estilo e o clima da cena. */
export function enrich(prompt, config) {
  const style = styleById(config.style);
  const parts = [prompt.trim().replace(/[.\s]+$/, ""), themeOf(prompt).mood];
  if (style.hint) parts.push(style.hint);
  parts.push("balanced composition", "rich detail");
  return parts.join(", ");
}

function replyFor(prompt, config, count, variationOf) {
  const theme = themeOf(prompt);
  const style = styleById(config.style);
  const looks = style.id === "none" ? "" : ` in a ${style.name.toLowerCase()} treatment`;
  if (variationOf) return `Here ${count === 1 ? "is a new take" : `are ${count} new takes`} on that image: same idea, different light and details.`;
  const lead = count === 1 ? "Here it is" : `Here are ${count} images`;
  return `${lead}: ${theme.label}${looks}, with ${theme.mood}. Open one to see it full size, or ask for variations.`;
}

/**
 * Gera imagens de mentira: espera um tempo que depende do modelo, da qualidade e do tamanho, avisando cada fase.
 * Resolve com `{ images, revised, reply, seconds, cost }`; rejeita com AbortError se `signal` for acionado.
 */
export function simulateGeneration({ prompt, config, seedBase = null, variationOf = null }, { signal, onPhase, onProgress } = {}) {
  const plan = estimate(config);
  const total = plan.seconds * 1000;
  const started = performance.now();
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(abortError());
    let phase = -1;
    const tick = () => {
      const progress = Math.min(1, (performance.now() - started) / total);
      onProgress?.(progress);
      const next = Math.min(PHASES.length - 1, Math.floor(progress * PHASES.length));
      if (next !== phase) onPhase?.(PHASES[(phase = next)], phase);
    };
    tick();
    const timer = setInterval(tick, 120);
    const finish = setTimeout(() => {
      clearInterval(timer);
      onProgress?.(1);
      const model = modelById(config.model);
      const images = Array.from({ length: config.count }, (_, index) => ({
        id: uid(),
        seed: seedBase !== null ? seedBase + index * 7919 : config.randomSeed ? randomSeed() : config.seed + index,
        width: plan.width, height: plan.height,
      }));
      resolve({
        images, model: model.id, cost: plan.cost, seconds: Math.round((performance.now() - started) / 100) / 10,
        revised: config.enhance ? enrich(prompt, config) : prompt.trim(),
        reply: replyFor(prompt, config, images.length, variationOf),
      });
    }, total);
    signal?.addEventListener("abort", () => {
      clearInterval(timer);
      clearTimeout(finish);
      reject(abortError());
    }, { once: true });
  });
}

/** Opções do `renderArt` para uma imagem guardada na conversa (usa o que valia quando ela foi gerada). */
export function artOptions(message, image) {
  const { prompt, config } = message;
  const quality = QUALITIES[config.quality] ?? QUALITIES.standard;
  return { prompt, seed: image.seed, width: image.width, height: image.height, style: config.style, detail: quality.detail, variance: Math.min(1, config.temperature / 1.5) };
}
