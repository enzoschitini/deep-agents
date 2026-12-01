"""A Laura precisa enxergar a base vetorial e saber quando usá-la."""
from deep_agents.harness.streaming.actions.labels import tool_hint
from deep_agents.harness.toolkit.build_toolkit import ToolkitBuilder
from tests.fakes import laura_prompts, laura_spec

RULE = "10_base_de_conhecimento.md"


def test_agent_toolkit_includes_the_vector_search():
    spec = laura_spec()
    toolkit = ToolkitBuilder(spec.toolkit_config(), groups=spec.group_factories())

    assert {"similarity_search", "internet_search"} <= toolkit.tool_names()


def test_a_loaded_rule_tells_the_agent_that_the_base_means_the_vector_store():
    prompts = laura_prompts()

    assert f"/prompts/rules/{RULE}" in prompts.memory_files
    text = (prompts.root / prompts.RULES_DIR / RULE).read_text(encoding="utf-8")
    assert "similarity_search" in text
    assert "vector store" in text


def test_system_prompt_no_longer_presents_the_web_as_the_only_source():
    assert "similarity_search" in laura_prompts().system_prompt


def test_terminal_shows_what_was_searched_in_the_base():
    assert tool_hint("similarity_search", {"query": "perfumes"}) == "«perfumes»"
