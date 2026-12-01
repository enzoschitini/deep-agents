"""O agente configurado no `bootstrap` precisa enxergar a base vetorial e saber quando usá-la."""
from deep_agents.bootstrap import TOOLKIT
from deep_agents.prompts.agent_prompts import AgentPrompts
from deep_agents.streaming.actions.labels import TOOL_SUMMARIES
from deep_agents.toolkit.build_toolkit import ToolkitBuilder

RULE = "10_base_de_conhecimento.md"


def test_agent_toolkit_includes_the_vector_search():
    assert {"similarity_search", "internet_search"} <= ToolkitBuilder(TOOLKIT).tool_names()


def test_a_loaded_rule_tells_the_agent_that_the_base_means_the_vector_store():
    prompts = AgentPrompts()

    assert f"/prompts/rules/{RULE}" in prompts.memory_files
    text = (prompts.root / prompts.RULES_DIR / RULE).read_text(encoding="utf-8")
    assert "similarity_search" in text
    assert "vector store" in text


def test_system_prompt_no_longer_presents_the_web_as_the_only_source():
    assert "similarity_search" in AgentPrompts().system_prompt


def test_terminal_shows_what_was_searched_in_the_base():
    assert TOOL_SUMMARIES["similarity_search"]({"query": "perfumes"}) == "«perfumes»"
