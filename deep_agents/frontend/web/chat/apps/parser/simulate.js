const NAME_HINT = /nome|name|cliente|autore|persona/i;
const AGE_HINT = /et[àa]|age|anni|years/i;
const EMAIL = /[\w.+-]+@[\w-]+\.[\w.-]+/;
const NUMBER = /-?\d+(?:[.,]\d+)?/g;
const CAPITALIZED = /\b\p{Lu}\p{Ll}+(?:\s+\p{Lu}\p{Ll}+)*/gu;

const estimateTokens = (text) => Math.max(1, Math.round(text.length / 4));
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const numbersIn = (text) => (text.match(NUMBER) ?? []).map((raw) => Number(raw.replace(",", ".")));

function labelled(text, name) {
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/_/g, "[ _]");
  return text.match(new RegExp(`${escaped}\\s*[:=]\\s*([^,;\\n]+)`, "i"))?.[1]?.trim() ?? null;
}

/** Valor "inventado" por heurística simples: só para o front parecer vivo até o backend existir. */
function guess(model, node, text) {
  const { type, name } = node;
  const found = labelled(text, name);
  if (type === "string") {
    if (found) return found;
    if (/mail/i.test(name)) return text.match(EMAIL)?.[0] ?? null;
    if (NAME_HINT.test(name)) {
      const names = text.match(CAPITALIZED) ?? [];
      return names.find((candidate) => candidate.includes(" ")) ?? names.find((candidate, index) => index > 0) ?? names[0] ?? null;
    }
    return null;
  }
  if (type === "integer" || type === "number") {
    const own = found ? numbersIn(found)[0] : undefined;
    const raw = own ?? (AGE_HINT.test(name) ? numbersIn(text.match(/(\d+)\s*(?:anni|years|ans)/i)?.[1] ?? "")[0] : undefined) ?? numbersIn(text)[0];
    if (raw === undefined) return null;
    return type === "integer" ? Math.round(raw) : raw;
  }
  if (type === "boolean") return found ? !/^(no|false|non)/i.test(found) : new RegExp(name.replace(/_/g, " "), "i").test(text);
  if (type === "enum") return (node.options ?? []).find((option) => text.toLowerCase().includes(option.toLowerCase().replace(/_/g, " "))) ?? null;
  if (type === "object") return build(model, node.id, text);
  if (type === "array") {
    const item = model.children(node.id)[0];
    if (!item) return [];
    if (item.type === "integer" || item.type === "number") return numbersIn(text);
    if (item.type === "string") return (text.match(CAPITALIZED) ?? []).slice(0, 5);
    return [build(model, item.id, text)].filter((value) => value !== null);
  }
  return null;
}

function build(model, id, text) {
  const result = {};
  for (const kid of model.children(id)) result[kid.name] = guess(model, kid, text);
  return result;
}

function missing(model, id, value, path = "") {
  const errors = [];
  for (const kid of model.children(id)) {
    const here = path ? `${path}.${kid.name}` : kid.name;
    const got = value?.[kid.name];
    if (kid.required && (got === null || got === undefined)) errors.push(`Campo obbligatorio mancante: ${here}`);
    else if (kid.type === "object" && got) errors.push(...missing(model, kid.id, got, here));
  }
  return errors;
}

/** Simula uma execução do parser: devolve o mesmo formato que o backend deverá devolver. */
export async function simulateParse({ model, text, config }) {
  const started = performance.now();
  await pause(700 + Math.random() * 700);
  const root = model.root;
  const data = root ? build(model, root.id, text) : {};
  const errors = root ? missing(model, root.id, data) : ["Lo schema è vuoto"];
  const output = JSON.stringify(data);
  return {
    ok: errors.length === 0 || !config.strict,
    valid: errors.length === 0,
    data,
    errors,
    usage: {
      input: estimateTokens(text + config.systemPrompt + JSON.stringify(model.toJsonSchema())),
      output: Math.min(estimateTokens(output), config.maxTokens),
    },
    latency: (performance.now() - started) / 1000,
    model: config.model,
  };
}
