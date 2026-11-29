"""Criação de posts: a skill chega ao agente real (offline), é legível e o resto do prompt não a contradiz."""
from langchain_core.messages import AIMessage

from deep_agents.agent import AgentBuilder
from deep_agents.memory.build_memory import MemoryBuilder
from deep_agents.model.llm_gateway import LLMGateway
from deep_agents.model.model_config import ModelConfig
from deep_agents.prompts.agent_prompts import AgentPrompts
from deep_agents.subagents.agents.writer import WriterSubagent
from deep_agents.toolkit.build_toolkit import ToolkitBuilder
from tests.fakes import FakeTavily, ScriptedChat, tool_call, tool_round

SKILL = "post-redes-sociais"
SKILL_PATH = f"/prompts/skills/{SKILL}/SKILL.md"
RULE = "11_posts.md"


def run_agent(script):
    """Agente real (create_deep_agent + middlewares) com modelo de roteiro; devolve (modelo, estado final)."""
    config = ModelConfig.from_spec("openai:gpt-6.1-sol")
    fake = ScriptedChat(script=script)
    builder = AgentBuilder(config, memory=MemoryBuilder(database="fake_vectorial"))
    builder.gateway = LLMGateway(config, model=fake)
    builder.toolkit = ToolkitBuilder(groups={"tavily": FakeTavily})
    agent, _ = builder.build()
    state = agent.invoke({"messages": [{"role": "user", "content": "crie um post"}]})
    return fake, state


def test_the_skill_is_still_in_context_when_the_post_is_written():
    """Um post lê a skill e faz várias buscas grandes; o resumo de contexto não pode apagá-la no meio do turno."""
    skill = tool_call("read_file", {"file_path": SKILL_PATH, "limit": 1000})
    # medido num turno real: ~7 mil tokens por busca, até 6 buscas por post
    searches = [tool_call("internet_search", {"query": f"produto {i}", "max_results": 30}) for i in range(6)]
    script = [tool_round(skill), tool_round(*searches[:3]), *(tool_round(s) for s in searches[3:]), AIMessage("post")]

    fake, state = run_agent(script)

    assert not fake.calls("summary")
    assert any("## 5. Entregue neste formato" in str(m.content) for m in state["messages"] if m.type == "tool")


def rule_text(name):
    prompts = AgentPrompts()
    return (prompts.root / prompts.RULES_DIR / name).read_text(encoding="utf-8")


def test_the_model_is_told_the_skill_exists_and_when_to_use_it():
    fake, _ = run_agent([AIMessage(content="ok")])

    system = fake.calls("main")[0][3]
    assert f"**{SKILL}**:" in system
    assert SKILL_PATH in system


def test_the_model_can_read_the_whole_skill():
    read = tool_call("read_file", {"file_path": SKILL_PATH, "limit": 1000})
    _, state = run_agent([tool_round(read), AIMessage(content="ok")])

    [result] = [m for m in state["messages"] if m.type == "tool"]
    body = (AgentPrompts().root / "skills" / SKILL / "SKILL.md").read_text(encoding="utf-8")
    last_line = body.rstrip().splitlines()[-1]
    assert last_line in str(result.content)


def test_an_always_loaded_rule_orders_reading_the_skill_before_searching():
    assert f"/prompts/rules/{RULE}" in AgentPrompts().memory_files
    text = rule_text(RULE)
    assert SKILL_PATH in text
    assert "antes de qualquer busca" in text


def test_the_prompt_no_longer_caps_every_answer_at_three_sentences():
    fake, _ = run_agent([AIMessage(content="ok")])

    assert "máximo 3 frases" not in fake.calls("main")[0][3]


def test_the_last_block_of_the_prompt_recalls_where_a_post_answer_starts_and_ends():
    # os modelos menores só mantêm o formato quando o lembrete está perto do histórico
    fake, _ = run_agent([AIMessage(content="ok")])

    system = fake.calls("main")[0][3]
    assert "**Post para" in system and "**Fonte:**" in system


def test_posts_about_the_base_are_not_sent_to_the_web_writer():
    assert "base de conhecimento" in WriterSubagent.description
    assert SKILL in rule_text("08_subagentes.md")
