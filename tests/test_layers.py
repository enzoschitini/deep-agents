"""A regra de dependência entre as camadas: `harness` <- `agents` e `applications` <- `frontend`."""
import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "deep_agents"
LAYERS = ("harness", "agents", "applications", "frontend")
AGENT_WORDS = ("Laura", "pesquisador", "redator", "internet_search", "similarity_search")


def imported_names(source: str, module: str) -> list[tuple[int, str]]:
    """(linha, nome completo) de tudo o que `source`, o módulo `module`, importa."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [(node.lineno, alias.name) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parent = module.split(".")[:-node.level]
                base = ".".join([*parent, base] if base else parent)
            found += [(node.lineno, f"{base}.{alias.name}") for alias in node.names]
    return found


def forbidden(module: str, name: str) -> bool:
    """O módulo `module` (ex.: deep_agents.harness.spec) pode importar `name`?"""
    parts = name.split(".")
    if parts[0] != "deep_agents" or len(parts) < 2:
        return False
    own, target = module.split(".")[1], parts[1]
    if target not in LAYERS:
        return True
    if own == "harness":
        return target != "harness"
    if own in ("agents", "applications"):
        return target not in ("harness", own)
    if target in ("agents", "applications"):
        return parts[:3] != ["deep_agents", target, "catalog"]
    return target == "frontend" and parts[2:3] != module.split(".")[2:3]


def violations(source: str, module: str) -> list[str]:
    return [f"{module}:{line} importa {name}" for line, name in imported_names(source, module) if forbidden(module, name)]


def sources(layer: str):
    for path in sorted((PACKAGE / layer).rglob("*.py")):
        module = ".".join(path.relative_to(PACKAGE.parent).with_suffix("").parts)
        yield path, module, path.read_text(encoding="utf-8")


def test_the_check_catches_each_kind_of_violation():
    cases = [
        ("deep_agents.harness.x", "from deep_agents.agents.catalog import load_agent"),
        ("deep_agents.harness.x", "from deep_agents import frontend"),
        ("deep_agents.agents.x", "def f():\n    import deep_agents.frontend.cli"),
        ("deep_agents.frontend.cli.x", "from deep_agents.agents.laura import texts"),
        ("deep_agents.frontend.web.x", "from deep_agents.frontend.cli.renderer import format_metrics"),
        ("deep_agents.harness.x", "from deep_agents.bootstrap import MODEL"),
        ("deep_agents.applications.x", "from deep_agents.agents.laura import texts"),
        ("deep_agents.agents.x", "from deep_agents.applications.parser import parser"),
        ("deep_agents.frontend.web.x", "from deep_agents.applications.parser import parser"),
    ]
    for module, source in cases:
        assert violations(source, module), f"{module} deveria ser barrado: {source}"


def test_the_check_accepts_the_allowed_directions():
    cases = [
        ("deep_agents.agents.x", "from deep_agents.harness.spec import AgentSpec"),
        ("deep_agents.frontend.cli.x", "from deep_agents.agents.catalog import load_agent"),
        ("deep_agents.frontend.cli.x", "from deep_agents.frontend.cli.theme import MUTED"),
        ("deep_agents.harness.x", "import json"),
        ("deep_agents.applications.parser.x", "from deep_agents.harness.model.llm_gateway import LLMGateway"),
        ("deep_agents.frontend.web.x", "from deep_agents.applications.catalog import APPLICATIONS"),
    ]
    for module, source in cases:
        assert not violations(source, module), f"{module} deveria poder: {source}"


def test_no_layer_imports_what_it_may_not():
    found = [item for layer in LAYERS for _, module, source in sources(layer) for item in violations(source, module)]

    assert found == []


def test_the_harness_knows_nothing_about_a_particular_agent():
    found = [f"{path.relative_to(PACKAGE)}:{number} cita {word}"
             for path, _, source in sources("harness")
             for number, line in enumerate(source.splitlines(), 1)
             for word in AGENT_WORDS if word in line]

    assert found == []


def test_only_the_layers_hold_code_in_the_package():
    loose = [p.relative_to(PACKAGE).as_posix() for p in PACKAGE.rglob("*.py")
             if p.relative_to(PACKAGE).parts[0] not in (*LAYERS, "docs", "data")]

    assert loose == []
