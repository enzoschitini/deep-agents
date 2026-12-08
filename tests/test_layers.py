"""A regra de dependência entre as camadas: `storage` <- `harness` <- `agents` e `applications` <- `frontend`."""
import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "src"
LAYERS = ("storage", "harness", "agents", "applications", "frontend")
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
    """O módulo `module` (ex.: src.harness.spec) pode importar `name`?"""
    parts = name.split(".")
    if parts[0] != "src" or len(parts) < 2:
        return False
    own, target = module.split(".")[1], parts[1]
    if target not in LAYERS:
        return True
    if own == "storage":
        return target != "storage"
    if target == "storage":
        return False
    if own == "harness":
        return target != "harness"
    if own in ("agents", "applications"):
        return target not in ("harness", own)
    if target in ("agents", "applications"):
        return parts[:3] != ["src", target, "catalog"]
    return target == "frontend" and parts[2:3] != module.split(".")[2:3]


def violations(source: str, module: str) -> list[str]:
    return [f"{module}:{line} importa {name}" for line, name in imported_names(source, module) if forbidden(module, name)]


def sources(layer: str):
    for path in sorted((PACKAGE / layer).rglob("*.py")):
        module = ".".join(path.relative_to(PACKAGE.parent).with_suffix("").parts)
        yield path, module, path.read_text(encoding="utf-8")


def test_the_check_catches_each_kind_of_violation():
    cases = [
        ("src.harness.x", "from src.agents.catalog import load_agent"),
        ("src.harness.x", "from src import frontend"),
        ("src.agents.x", "def f():\n    import src.frontend.cli"),
        ("src.frontend.cli.x", "from src.agents.laura import texts"),
        ("src.frontend.web.x", "from src.frontend.cli.renderer import format_metrics"),
        ("src.harness.x", "from src.bootstrap import MODEL"),
        ("src.applications.x", "from src.agents.laura import texts"),
        ("src.agents.x", "from src.applications.parser import parser"),
        ("src.frontend.web.x", "from src.applications.parser import parser"),
        ("src.storage.x", "from src.harness.paths import REPO_ROOT"),
    ]
    for module, source in cases:
        assert violations(source, module), f"{module} deveria ser barrado: {source}"


def test_the_check_accepts_the_allowed_directions():
    cases = [
        ("src.agents.x", "from src.harness.spec import AgentSpec"),
        ("src.frontend.cli.x", "from src.agents.catalog import load_agent"),
        ("src.frontend.cli.x", "from src.frontend.cli.theme import MUTED"),
        ("src.harness.x", "import json"),
        ("src.applications.parser.x", "from src.harness.model.llm_gateway import LLMGateway"),
        ("src.frontend.web.x", "from src.applications.catalog import APPLICATIONS"),
        ("src.harness.x", "from src.storage.factory import Storage"),
        ("src.frontend.web.x", "from src.storage.base import StorageError"),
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
