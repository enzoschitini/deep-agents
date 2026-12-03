import { PASSAGE_COUNT, hashOf } from "./compose.js";

/** Chave em que a tela Knowledge guarda as bases (só leitura aqui: o conteúdo dos arquivos nunca fica no navegador). */
const KNOWLEDGE_KEY = "deep-agents:knowledge";
const MAX_SOURCES = 6;

export const MAX_NOTE = 6000;

/** Bases de conhecimento já criadas na tela Knowledge (lista vazia se não houver nenhuma). */
export function knowledgeBases() {
  try {
    const bases = JSON.parse(globalThis.localStorage?.getItem(KNOWLEDGE_KEY) ?? "[]");
    return Array.isArray(bases) ? bases.filter((base) => base?.id && Array.isArray(base.files)) : [];
  } catch {
    return [];
  }
}

const wordsOf = (text) => text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().split(/[^a-z0-9]+/).filter((word) => word.length > 2);

const readyFiles = (base) => base.files.filter((file) => file.status !== "processing");

/** A frase da anotação que mais se parece com o briefing (ou a primeira). */
function bestSentence(text, brief) {
  const wanted = new Set(wordsOf(brief));
  const sentences = text.replace(/\s+/g, " ").trim().split(/(?<=[.!?])\s+/).filter(Boolean);
  const scored = sentences.map((sentence, index) => ({ sentence, index, score: wordsOf(sentence).filter((word) => wanted.has(word)).length }));
  scored.sort((a, b) => b.score - a.score || a.index - b.index);
  const best = scored[0]?.sentence ?? text;
  return best.length > 170 ? `${best.slice(0, 169).trimEnd()}…` : best;
}

export const hostOf = (url) => {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
};

export const titleOfNote = (text) => {
  const first = text.trim().split(/\n/)[0].replace(/\s+/g, " ");
  return first.length > 38 ? `${first.slice(0, 37)}…` : first || "Note";
};

/** Quantas fontes valem hoje: bases escolhidas com arquivo pronto, anotações coladas e links. */
export function countSources(config) {
  if (!config.useSources) return 0;
  const bases = knowledgeBases().filter((base) => config.sourceKbs.includes(base.id) && readyFiles(base).length);
  return bases.length + config.notes.length + config.urls.length;
}

/**
 * "Busca" simulada: dos arquivos das bases escolhidas pega os que mais combinam com o briefing pelo nome (até 2 por base).
 * Anotações coladas entram com uma frase delas de verdade; links viram um trecho de mentira (a página não é lida).
 */
export function pickSources(brief, config) {
  if (!config.useSources) return [];
  const wanted = new Set(wordsOf(brief));
  const found = [];
  for (const base of knowledgeBases().filter((item) => config.sourceKbs.includes(item.id))) {
    const ranked = readyFiles(base)
      .map((file) => ({ file, score: wordsOf(file.name).filter((word) => wanted.has(word)).length }))
      .sort((a, b) => b.score - a.score || a.file.name.localeCompare(b.file.name));
    for (const { file } of ranked.slice(0, 2)) {
      found.push({ id: `${base.id}:${file.id}`, kind: "file", name: file.name, base: base.name, pi: hashOf(file.name + brief) % PASSAGE_COUNT });
    }
  }
  for (const note of config.notes) found.push({ id: note.id, kind: "note", name: note.title, snippet: bestSentence(note.text, brief) });
  for (const link of config.urls) found.push({ id: link.id, kind: "link", name: hostOf(link.url), url: link.url, pi: hashOf(link.url + brief) % PASSAGE_COUNT });
  return found.slice(0, MAX_SOURCES);
}
