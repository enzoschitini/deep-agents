"""Definição da Laura: tudo o que este agente escolhe.

Teste (sem custo): `uv run --with pytest python -m pytest tests/test_agents.py -k laura`.
Conversar (chama o modelo, com custo): `uv run python -m deep_agents.frontend.cli --agent laura`.
"""

from pathlib import Path

from deep_agents.agents.laura import profile, texts
from deep_agents.agents.shared.subagents.researcher import ResearcherSubagent
from deep_agents.agents.shared.subagents.writer import WriterSubagent
from deep_agents.agents.shared.tools.tavily import TavilyTools
from deep_agents.agents.shared.tools.vector_db.tool import VectorDbTools
from deep_agents.harness.model.model_config import ModelConfig
from deep_agents.harness.paths import DATA_DIR, WORKSPACE_DIR
from deep_agents.harness.spec import AgentSpec, MemorySettings, PromptSpec

HERE = Path(__file__).resolve().parent

# Modelo inicial, no formato "provider:modelo". Na CLI: "/" lista os comandos e "/modello" troca de modelo.
#   openai:gpt-5.4 · openai:gpt-5-mini · anthropic:claude-sonnet-5-5 · google_genai:...
MODEL_SPEC = "openai:gpt-6.1-sol"

# Resumo do contexto (SummarizationMiddleware): dispara quando o contexto enviado ao modelo (system prompt +
# tools + conversa, ~15 mil tokens só de base) passa de `trigger_tokens`; as mensagens antigas viram um resumo.
# O teto precisa folgar um turno inteiro: um post lê a skill e faz até 6 buscas na base (~7 mil tokens cada).
# Com 30 mil, o resumo apagava a skill no meio do turno: o modelo a relia (ou escrevia sem ela).
# É por TOKENS e não por nº de mensagens porque uma pesquisa na web enche o contexto de resultados e conta várias
# mensagens por rodada. Como a CLI reenvia só o texto da conversa a cada turno, este teto só é alcançado em
# conversas muito longas. Limitação: o agente é chamado sem checkpointer, então o resumo não persiste entre
# turnos; passado o teto, ele é refeito a cada pergunta.
# `trim_tokens`: teto do histórico antigo enviado ao modelo que resume. None = envia tudo (recomendado): com um
# número, o que passar é CORTADO do começo e fatos como o nome do usuário se perdem.
MEMORY = MemorySettings(database="local_csv", trigger_tokens=100_000, trim_tokens=None, keep_messages=2)

# Botões da tela inicial da interface web: (rótulo, texto que vai para o campo de escrita).
SUGGESTIONS = (
    ("Latest news", "Find the latest news about LangChain"),
    ("Write a post", "Write a LinkedIn post"),
    ("Explain", "Explain dynamic subagents"),
    ("Compare", "Compare two agent frameworks"),
)


def build_spec() -> AgentSpec:
    """A definição da Laura."""
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    return AgentSpec(
        id="laura",
        name="Laura",
        description=(
            "Research and content assistant. Searches the internal knowledge base and the web, "
            "then writes sourced answers, reports and ready-to-publish social media posts."
        ),
        model=ModelConfig.from_spec(
            MODEL_SPEC,
            temperature=None,   # None = padrão do modelo (ou 0.0–2.0). Na CLI: /temperatura
            thinking=None,      # None = padrão | "off" | "low" | "medium" | "high". Na CLI: /thinking
            timeout=120,
            max_retries=2,
        ),
        workspace=WORKSPACE_DIR,   # data/workspace/: o agente só enxerga e grava aqui
        data_dir=DATA_DIR,
        prompts=PromptSpec(
            root=HERE / "prompts",
            system_prompt=texts.SYSTEM_PROMPT,
            today_prompt=texts.TODAY_PROMPT,
            summary_prompt=texts.SUMMARY_PROMPT,
        ),
        profile=profile.build_profile(),
        tool_groups={"tavily": TavilyTools, "vector_db": VectorDbTools},
        subagents=(ResearcherSubagent, WriterSubagent),
        memory=MEMORY,
        # Subagents dinâmicos: o principal ganha a tool `eval` e despacha os subagents acima com `task()`.
        # Só é usado quando o pedido contém "workflow" (ver prompts/rules/09_workflow.md).
        dynamic_subagents=True,
        # Teto de chamadas ao modelo por resposta; cada rodada de tools + a resposta final contam como chamadas.
        model_call_limit=10,
        # Teto de CADA tarefa delegada a um subagent (o de cima não vale para eles).
        subagent_call_limit=6,
        # Quantos `task()` despachados de dentro do `eval` rodam ao mesmo tempo: mais alto, mais custo e rate limit.
        dynamic_concurrency=6,
        suggestions=SUGGESTIONS,
    )
