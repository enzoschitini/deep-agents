import { logger } from "../../js/core/log.js";
import { SchemaModel } from "./schema.js";

const log = logger("parser:state");
const KEY = "deep_agents.apps.parser";

export const MODELS = [
  ["anthropic:claude-sonnet-5-5", "Claude Sonnet 5.5"],
  ["anthropic:claude-haiku-5-5", "Claude Haiku 5.5"],
  ["anthropic:claude-opus-5-5", "Claude Opus 5.5"],
  ["openai:gpt-5", "GPT-5"],
];

export const DEFAULT_PROMPT = "Sei un parser. Leggi il testo dell'utente ed estrai solo le informazioni richieste dallo schema. "
  + "Se un'informazione non c'è nel testo, usa null: non inventare nulla.";

export const SAMPLE_TEXT = "Ieri ho parlato con Marco Rossi, ha 34 anni e vive a Torino. Mi ha lasciato la sua email: marco.rossi@example.com.";

export const defaults = () => ({
  text: "", fileName: "", model: MODELS[0][0], maxTokens: 1024, temperature: 0, retries: 1, strict: true, systemPrompt: DEFAULT_PROMPT,
});

/** Rascunho do parser guardado só neste navegador (o backend ainda não existe). */
export class DraftStore {
  constructor() {
    this.config = defaults();
    this.schema = new SchemaModel();
    this.restore();
  }

  restore() {
    try {
      const saved = JSON.parse(localStorage.getItem(KEY) ?? "null");
      if (!saved) return;
      this.config = { ...defaults(), ...saved.config };
      if (saved.schema?.length) this.schema = new SchemaModel(saved.schema);
    } catch (error) {
      log.error("rascunho não restaurado", error);
    }
  }

  save() {
    try {
      localStorage.setItem(KEY, JSON.stringify({ config: this.config, schema: this.schema.toJSON() }));
    } catch (error) {
      log.error("rascunho não salvo", error);
    }
  }

  reset() {
    this.config = defaults();
    this.schema.reset();
    this.save();
  }
}
