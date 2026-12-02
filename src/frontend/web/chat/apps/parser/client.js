/** Monta o corpo que o backend do Parser espera a partir do rascunho da tela. */
export function buildRequest({ config, schema }) {
  return {
    text: config.text,
    system_prompt: config.systemPrompt,
    spec: schema.toSpec(),
    model: config.model,
    max_tokens: config.maxTokens,
    temperature: config.temperature,
    retries: config.retries,
  };
}

/** Executa o parser no backend; devolve `{ data, usage, latency, model, attempts, cost }` ou levanta Error com a mensagem para o usuário. */
export async function runParser(service, draft) {
  const answer = await service.run(buildRequest(draft));
  return {
    data: answer.data ?? {},
    usage: answer.usage ?? { input: 0, output: 0 },
    latency: answer.latency ?? 0,
    model: answer.model ?? draft.config.model,
    attempts: answer.attempts ?? 1,
    cost: answer.cost_usd ?? null,
  };
}
