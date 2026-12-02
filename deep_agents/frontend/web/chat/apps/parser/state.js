import { logger } from "../../js/core/log.js";
import { SchemaModel } from "./schema.js";

const log = logger("parser:state");
const KEY = "deep_agents.apps.parser";

export const FALLBACK_MODELS = ["anthropic:claude-sonnet-5-5", "anthropic:claude-haiku-5-5", "openai:gpt-5"];

export const DEFAULT_PROMPT = "You are a parser. Read the user's text and extract only the information the schema asks for. "
  + "If a piece of information is not in the text, use null: do not invent anything.";

/** Italian defaults saved by earlier versions: a draft that still has them is moved to the English defaults. */
const LEGACY_PROMPT = "Sei un parser. Leggi il testo dell'utente ed estrai solo le informazioni richieste dallo schema. "
  + "Se un'informazione non c'è nel testo, usa null: non inventare nulla.";
const LEGACY_EXAMPLE_NAMES = "persona,nome,eta";

export const SAMPLE_TEXT = "Yesterday I spoke with Marco Rossi, who is 34 and lives in Turin. He left me his email: marco.rossi@example.com.";

export const defaults = () => ({
  text: "", fileName: "", model: FALLBACK_MODELS[0], maxTokens: 1024, temperature: null, retries: 1, systemPrompt: DEFAULT_PROMPT, template: "simple",
});

/** Rascunho do parser (schema e configuração) guardado só neste navegador. */
export class DraftStore {
  constructor() {
    this.config = defaults();
    this.schema = new SchemaModel();
    this.models = [...FALLBACK_MODELS];
    this.restore();
  }

  /** Modelos vindos do servidor; o modelo guardado só fica se ainda existir. */
  setModels(models, preferred) {
    if (!models?.length) return;
    this.models = models;
    if (!models.includes(this.config.model)) this.config.model = models.includes(preferred) ? preferred : models[0];
  }

  restore() {
    try {
      const saved = JSON.parse(localStorage.getItem(KEY) ?? "null");
      if (!saved) return;
      this.config = { ...defaults(), ...saved.config };
      if (saved.version !== 2) this.config.temperature = null;
      if (this.config.systemPrompt === LEGACY_PROMPT) this.config.systemPrompt = DEFAULT_PROMPT;
      const legacyExample = saved.schema?.map((node) => node.name).join(",") === LEGACY_EXAMPLE_NAMES;
      if (saved.schema?.length && !legacyExample) this.schema = new SchemaModel(saved.schema);
    } catch (error) {
      log.error("rascunho não restaurado", error);
    }
  }

  save() {
    try {
      localStorage.setItem(KEY, JSON.stringify({ version: 2, config: this.config, schema: this.schema.toJSON() }));
    } catch (error) {
      log.error("rascunho não salvo", error);
    }
  }

  /** Loads a template's schema, text and prompt (`schema: null` is the built-in minimal example). */
  applyTemplate(template) {
    Object.assign(this.config, { template: template.id, text: template.text, fileName: "", systemPrompt: template.systemPrompt });
    if (template.schema) {
      this.schema.load(template.schema, { silent: true });
      this.schema.tidy({ silent: true });
      this.schema.emit();
    } else this.schema.reset();
    this.save();
  }

  reset() {
    this.config = defaults();
    this.schema.reset();
    this.save();
  }
}
