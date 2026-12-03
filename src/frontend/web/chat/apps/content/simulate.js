import { hashOf } from "./compose.js";
import { estimate, modelById, pickBatchConfig, platformById, uid } from "./state.js";
import { pickSources } from "./sources.js";

/** Fases mostradas enquanto "escreve" (a de fontes só aparece quando há fontes). */
export const phasesFor = (hasSources) => [
  "Reading your brief",
  ...(hasSources ? ["Searching your sources"] : []),
  "Choosing an angle",
  "Writing the drafts",
  "Checking tone and length",
];

const abortError = () => new DOMException("Writing stopped.", "AbortError");
const randomSeed = () => Math.floor(Math.random() * 2 ** 31);

const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;

function replyFor(batch, config) {
  const names = batch.drafts.map((draft) => platformById(draft.platform).short);
  const list = names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names[0];
  const grounded = batch.sources.length
    ? ` I used ${plural(batch.sources.length, "source")} you attached.`
    : config.useSources ? " No usable sources were attached, so I wrote it from your brief alone." : "";
  return `Here ${batch.drafts.length === 1 ? "is a draft" : `are ${batch.drafts.length} drafts`} for ${list}, with ${plural(config.variants, "variation")} each.${grounded} Refine any of them below, or turn one into another channel.`;
}

/**
 * ÚNICA fronteira com o backend futuro. Escreve os rascunhos de mentira: espera um tempo que depende do modelo, dos canais e das fontes,
 * avisando cada fase. Resolve com o lote `{ brief, config, sources, drafts, reply, seconds, cost, tokens }`; rejeita com AbortError se `signal` for acionado.
 * `sources` já escolhidas (ao transformar um rascunho em outro canal) evitam uma nova busca.
 */
export function simulateContent({ brief, platforms, config, sources = null, version = null }, { signal, onPhase, onProgress } = {}) {
  const found = sources ?? pickSources(brief, config);
  const phases = phasesFor(found.length > 0);
  const plan = estimate({ ...config, platforms }, found.length);
  const total = plan.seconds * 1000;
  const started = performance.now();
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(abortError());
    let phase = -1;
    const tick = () => {
      const progress = Math.min(1, (performance.now() - started) / total);
      onProgress?.(progress);
      const next = Math.min(phases.length - 1, Math.floor(progress * phases.length));
      if (next !== phase) onPhase?.(phases[(phase = next)], phase);
    };
    tick();
    const timer = setInterval(tick, 120);
    const finish = setTimeout(() => {
      clearInterval(timer);
      onProgress?.(1);
      const base = randomSeed();
      const baseSpec = { tone: config.tone, length: config.length, shift: 0, emoji: config.emoji, cta: config.cta, language: config.language, ...version };
      const batch = {
        brief, config: pickBatchConfig(config), sources: found,
        drafts: platforms.map((platform) => ({
          id: uid("d"), platform, active: 0,
          variants: Array.from({ length: config.variants }, (_, index) => ({
            id: uid("v"), at: 0, versions: [{ ...baseSpec, seed: (base + hashOf(platform) + index * 7919) >>> 0, label: "First draft" }],
          })),
        })),
      };
      resolve({
        ...batch, model: modelById(config.model).id, tokens: plan.tokens, cost: plan.cost,
        seconds: Math.round((performance.now() - started) / 100) / 10, reply: replyFor(batch, config),
      });
    }, total);
    signal?.addEventListener("abort", () => {
      clearInterval(timer);
      clearTimeout(finish);
      reject(abortError());
    }, { once: true });
  });
}
