"""Contrato dos agentes: definição, isolamento entre agentes, permissões, runtime e catálogo. Offline."""
from pathlib import Path

import pytest
from deepagents import HarnessProfile
from deepagents.middleware import filesystem
from deepagents.profiles.harness import harness_profiles as registry
from langchain_core.messages import AIMessage

from src.harness import paths
from src.harness.builder import AgentBuilder
from src.harness.model.llm_gateway import LLMGateway
from src.harness.model.model_config import ModelConfig
from src.harness.prompts.profile_scope import harness_profile_scope
from src.harness.prompts.workspace import WorkspaceAccess
from src.harness.runtime import AgentRuntime
from src.harness.spec import AgentSpec, AgentSpecError, MemorySettings, PromptSpec
from src.harness.storage.factory import StorageSettings
from src.harness.subagents.base import SubagentDef
from tests.fakes import FakeTavily, ScriptedChat

MODEL = ModelConfig.from_spec("openai:gpt-6.1-sol")


class Helper(SubagentDef):
    name = "ajudante"
    description = "Ajuda em uma tarefa."
    system_prompt = "Você ajuda."
    toolkit = {"tavily": {"enabled": True, "tools": None}}


def make_prompts(root: Path, **changes) -> PromptSpec:
    root.mkdir(parents=True, exist_ok=True)
    values = {"root": root, "system_prompt": "Agente de teste.", "today_prompt": " Hoje: {today}.",
              "summary_prompt": "Condense isto: {messages}", **changes}
    return PromptSpec(**values)


def make_spec(tmp_path: Path, name: str = "teste", **changes) -> AgentSpec:
    workspace = tmp_path / name / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    values = {"id": name, "model": MODEL, "workspace": workspace,
              "storage": StorageSettings(root=tmp_path / name / "data"),
              "prompts": make_prompts(tmp_path / name / "prompts"), "profile": HarnessProfile(),
              "tool_groups": {"tavily": FakeTavily}, "memory": MemorySettings(database="fake_vectorial"), **changes}
    return AgentSpec(**values)


def system_prompt_seen(spec: AgentSpec) -> str:
    fake = ScriptedChat(script=[AIMessage("ok")])
    builder = AgentBuilder(spec, MODEL)
    builder.gateway = LLMGateway(MODEL, model=fake)
    agent, _ = builder.build()
    agent.invoke({"messages": [{"role": "user", "content": "oi"}]})
    return fake.calls("main")[0][3]


# ------------------------------------------------------------------ definição
@pytest.mark.parametrize("changes", [
    {"id": "Com Espaço"},
    {"workspace": Path("pasta/que/nao/existe")},
    {"subagents": (Helper, Helper)},
    {"tool_groups": {"files": FakeTavily}},
])
def test_invalid_definition_is_rejected(tmp_path, changes):
    with pytest.raises(AgentSpecError):
        make_spec(tmp_path, **changes)


@pytest.mark.parametrize("changes", [
    {"summary_prompt": "sem marcador"},
    {"today_prompt": "sem marcador"},
    {"root": Path("pasta/que/nao/existe")},
])
def test_invalid_prompts_are_rejected(tmp_path, changes):
    root = tmp_path / "prompts"
    root.mkdir()
    values = {"root": root, "system_prompt": "s", "today_prompt": "{today}", "summary_prompt": "{messages}", **changes}
    with pytest.raises(AgentSpecError):
        PromptSpec(**values)


def test_the_harness_adds_the_files_group_bound_to_the_agent_workspace(tmp_path):
    spec = make_spec(tmp_path)
    (spec.workspace / "nota.txt").write_text("oi", encoding="utf-8")

    factories = spec.group_factories()
    attach = factories["files"](None).tools()["attach_file"]

    assert list(factories) == ["tavily", "files"]
    assert attach("/workspace/nota.txt") == "Arquivo nota.txt anexado à conversa para o usuário."
    assert spec.toolkit_config() == {name: {"enabled": True, "tools": None} for name in ("tavily", "files")}


def test_an_explicit_toolkit_config_wins(tmp_path):
    spec = make_spec(tmp_path, toolkit={"tavily": {"enabled": False}})

    assert spec.toolkit_config() == {"tavily": {"enabled": False}}


def test_a_subagent_keeps_a_group_the_main_agent_turned_off(tmp_path):
    spec = make_spec(tmp_path, toolkit={"tavily": {"enabled": False}}, subagents=(Helper,))
    builder = AgentBuilder(spec, MODEL)
    builder.gateway = LLMGateway(MODEL, model=ScriptedChat())

    assert builder.build_tools() == []
    assert [s["name"] for s in builder.build_subagents()] == ["ajudante"]


def test_an_agent_without_rules_or_skills_still_builds(tmp_path):
    spec = make_spec(tmp_path)
    builder = AgentBuilder(spec, MODEL)

    assert builder.prompts.memory_files == []
    assert builder.prompts.skills == []
    assert "Agente de teste." in system_prompt_seen(spec)


# ------------------------------------------------------------------ perfil
def test_two_agents_on_the_same_model_do_not_share_the_profile(tmp_path):
    first = make_spec(tmp_path, "um", profile=HarnessProfile(base_system_prompt="MARCA-UM"))
    second = make_spec(tmp_path, "dois", profile=HarnessProfile(system_prompt_suffix="MARCA-DOIS"))

    seen_first, seen_second = system_prompt_seen(first), system_prompt_seen(second)

    assert "MARCA-UM" in seen_first and "MARCA-DOIS" not in seen_first
    assert "MARCA-DOIS" in seen_second and "MARCA-UM" not in seen_second


def test_the_profile_registry_is_restored_even_when_creation_fails():
    key = "openai:modelo-de-teste"
    registry._ensure_harness_profiles_loaded()
    before = dict(registry._HARNESS_PROFILES)

    with pytest.raises(RuntimeError):
        with harness_profile_scope(key, HarnessProfile(base_system_prompt="temporario")):
            assert registry._get_harness_profile(key).base_system_prompt == "temporario"
            raise RuntimeError("falhou")

    assert dict(registry._HARNESS_PROFILES) == before


# ------------------------------------------------------------------ permissões
def allowed(workspace: WorkspaceAccess, path: str) -> bool:
    rules = workspace.permissions(read_only_mounts=["/prompts/"])
    return filesystem._check_fs_permission(rules, "write", path) == "allow"


@pytest.mark.parametrize("path", [
    "/workspace/agents/laura/prompts/rules/01_idioma.md",
    "/workspace/harness/memory/notas.md",
    "/workspace/frontend/web/chat/js/main.js",
    "/workspace/agents",
    "/prompts/rules/01_idioma.md",
    "/workspace/script.py",
    "/workspace/.env",
])
def test_the_agent_cannot_write_in_the_code_layers(path):
    assert not allowed(WorkspaceAccess(paths.PACKAGE_DIR), path)


@pytest.mark.parametrize("path", [
    "/workspace/agents./nota.md",
    "/workspace/harness /nota.md",
    "/workspace/agents::$INDEX_ALLOCATION/nota.md",
    "/workspace/HARNES~1/nota.md",
    "/workspace/script.py.",
    "/workspace/pasta/script.py::$DATA",
])
def test_windows_aliases_of_a_path_cannot_be_used_to_write(path):
    assert not allowed(WorkspaceAccess(paths.PACKAGE_DIR), path)


@pytest.mark.parametrize("path", ["/workspace/chave.key.", "/workspace/chave.pem::$DATA", "/workspace/SEGRED~1.KEY"])
def test_windows_aliases_of_a_secret_cannot_be_read(path):
    rules = WorkspaceAccess(paths.PACKAGE_DIR).permissions(read_only_mounts=["/prompts/"])

    assert filesystem._check_fs_permission(rules, "read", path) == "deny"


def test_the_agent_can_still_write_ordinary_files_and_data():
    workspace = WorkspaceAccess(paths.PACKAGE_DIR)

    for path in ("/workspace/relatorio.html", "/workspace/data/local_database.csv",
                 "/workspace/v1.2/notas finais.txt", "/workspace/~rascunho.md"):
        assert allowed(workspace, path), path


def test_a_workspace_inside_a_code_layer_stays_writable():
    assert allowed(WorkspaceAccess(paths.PACKAGE_DIR / "agents" / "x" / "workspace"), "/workspace/nota.md")


# ------------------------------------------------------------------ runtime
def test_runtime_keeps_everything_under_the_agent_storage_root(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "teste-sem-rede")
    spec = make_spec(tmp_path, memory=MemorySettings())

    runtime = AgentRuntime.start(spec)
    runtime.memory.record_turn("oi", "olá")

    assert (spec.storage.root / "collections" / "messages.json").is_file()
    assert runtime.attachments.workspace == spec.workspace
    assert runtime.tracer.options.base_dir == spec.storage.root / "tracing"
    assert runtime.stream_options.summary_marker == "Condense isto: {messages}"[:40]
    assert runtime.tracer.options.summary_marker == runtime.stream_options.summary_marker
    assert runtime.agent is not None and runtime.gateway.config.spec == MODEL.spec


def test_runtime_starts_without_credentials_and_remembers_why_there_is_no_agent(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_ADMIN_KEY", raising=False)

    runtime = AgentRuntime.start(make_spec(tmp_path))

    assert runtime.agent is None
    assert runtime.gateway.config.spec == MODEL.spec
    assert "OPENAI_API_KEY" in runtime.startup_error


def test_runtime_with_credentials_has_no_startup_error(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "teste-sem-rede")

    runtime = AgentRuntime.start(make_spec(tmp_path))

    assert runtime.agent is not None and runtime.startup_error is None


def test_changing_the_model_keeps_memory_and_toolkit_and_does_not_swap_by_itself(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "teste-sem-rede")
    runtime = AgentRuntime.start(make_spec(tmp_path))
    previous = runtime.agent

    agent, gateway = runtime.create_agent(ModelConfig.from_spec("openai:gpt-5-mini"))

    assert gateway.config.model_id == "gpt-5-mini"
    assert agent is not previous and runtime.agent is previous


# ------------------------------------------------------------------ catálogo
def test_unknown_agent_names_the_available_ones():
    from src.agents.catalog import load_agent

    with pytest.raises(AgentSpecError, match="laura"):
        load_agent("vendass")


def test_laura_declares_todays_agent():
    from src.agents.catalog import load_agent

    spec = load_agent("laura")

    assert spec.id == "laura"
    assert spec.model.spec == "openai:gpt-6.1-sol"
    assert (spec.model.timeout, spec.model.max_retries) == (120, 2)
    assert spec.workspace == paths.WORKSPACE_DIR
    assert spec.storage == StorageSettings()
    assert spec.storage.root == paths.LOCAL_DATABASE_DIR
    assert list(spec.group_factories()) == ["tavily", "vector_db", "files"]
    assert [s.name for s in spec.subagents] == ["pesquisador", "redator"]
    assert (spec.model_call_limit, spec.subagent_call_limit, spec.dynamic_concurrency) == (10, 6, 6)
    assert spec.dynamic_subagents
    assert spec.memory == MemorySettings("storage", 100_000, None, 2)
    assert [label for label, _ in spec.suggestions] == ["Latest news", "Write a post", "Explain", "Compare"]
