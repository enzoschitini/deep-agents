"""Ponte entre a tela do Parser (API web) e o parser: monta o modelo do schema, executa e devolve o JSON.

Como testar, na raiz do repositório (sem API):
    uv run python deep_agents/applications/parser/service.py

Confere: execução com sucesso e métricas, schema inválido, texto vazio, modelo que não acerta e opções.
Esperado na última linha: "service: ok". As mensagens de erro antes dela são provocadas pelo teste.
"""

import logging
import sys
import time
from pathlib import Path

# Permite rodar direto (botão Play / `python arquivo.py`): coloca a raiz do repo no sys.path.
_RAIZ = Path(__file__).resolve().parents[3]
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from deep_agents.applications.base import ApplicationError  # noqa: E402
from deep_agents.applications.parser.errors import (  # noqa: E402
    LOGGER_NAME,
    ConfigurationError,
    ExtractionError,
    InvalidInputError,
    ModelInvocationError,
    ModelRefusedError,
    ParserError,
)
from deep_agents.applications.parser.json_to_model import JsonModelBuilder  # noqa: E402
from deep_agents.applications.parser.parser import ParserConfig, TextParser  # noqa: E402
from deep_agents.harness.model.catalog import AVAILABLE_MODELS  # noqa: E402

logger = logging.getLogger(f"{LOGGER_NAME}.ParserService")

DEFAULT_MODEL = "anthropic:claude-sonnet-5-5"
MAX_RETRIES = 3
MAX_TOKENS_LIMIT = 64_000
MODEL_NAME = "Risultato"

_FAILURES: tuple[tuple[type[ParserError], int, str], ...] = (
    (InvalidInputError, 400, "Testo non valido"),
    (ConfigurationError, 400, "Configurazione non valida"),
    (ModelRefusedError, 422, "Il modello ha rifiutato la richiesta"),
    (ExtractionError, 422, "Il modello non ha prodotto un JSON valido secondo lo schema"),
    (ModelInvocationError, 502, "Chiamata al modello non riuscita"),
)


class ParserService:
    """Executa o parser a pedido da tela. Cada execução cria o seu TextParser (o servidor é multithread).

    Parâmetros:
        parser_factory: `(ParserConfig) -> TextParser`; os testes trocam por um parser com modelo falso.
    """

    def __init__(self, parser_factory=TextParser) -> None:
        """Guarda a fábrica de parsers."""
        self._factory = parser_factory

    def options(self) -> dict:
        """Modelos oferecidos (os mesmos do chat) e o padrão."""
        specs = [model.spec for model in AVAILABLE_MODELS]
        return {"models": specs, "default_model": DEFAULT_MODEL if DEFAULT_MODEL in specs else specs[0]}

    def run(self, payload: dict) -> dict:
        """Lê o payload da tela, executa o parser e devolve data, uso, tempo e modelo."""
        text = self._text(payload.get("text"))
        prompt = self._text(payload.get("system_prompt"), "Il system prompt è vuoto.")
        model_class = self._build_model(payload.get("spec"))
        config = self._config(payload)
        started = time.perf_counter()
        try:
            parser = self._factory(config)
            data = parser.parse(text, prompt, model_class)
        except ParserError as error:
            raise self._translate(error) from error
        report = getattr(parser, "last_report", None)
        return {
            "data": data,
            "usage": {"input": getattr(report, "input_tokens", 0), "output": getattr(report, "output_tokens", 0)},
            "attempts": getattr(report, "n_calls", 1),
            "cost_usd": getattr(report, "cost_usd", None),
            "latency": time.perf_counter() - started,
            "model": config.model,
        }

    @staticmethod
    def _text(value: object, message: str = "Il testo è vuoto.") -> str:
        """Devolve value como texto não vazio ou levanta ApplicationError(message)."""
        if not isinstance(value, str) or not value.strip():
            raise ApplicationError(message, 400)
        return value

    @staticmethod
    def _build_model(spec: object):
        """Converte o schema desenhado na tela (formato `$fields` do json_to_model) numa classe Pydantic."""
        if not isinstance(spec, dict) or not spec.get("$fields"):
            raise ApplicationError("Lo schema è vuoto: aggiungi almeno un campo.", 400)
        try:
            return JsonModelBuilder().build(spec, MODEL_NAME, mode="spec")
        except ParserError as error:
            raise ApplicationError(f"Schema non valido: {error}", 400) from error

    @staticmethod
    def _config(payload: dict) -> ParserConfig:
        """Monta o ParserConfig com os limites da tela, já recortados a valores seguros."""
        try:
            max_tokens = min(MAX_TOKENS_LIMIT, max(1, int(payload.get("max_tokens") or 1024)))
            retries = min(MAX_RETRIES, max(0, int(payload.get("retries") or 0)))
            temperature = payload.get("temperature")
            temperature = None if temperature is None else min(1.0, max(0.0, float(temperature)))
            return ParserConfig(
                model=str(payload.get("model") or DEFAULT_MODEL),
                temperature=temperature,
                max_tokens=max_tokens,
                max_attempts=retries + 1,
            )
        except (TypeError, ValueError) as error:
            raise ApplicationError("Impostazioni non valide.", 400) from error
        except ParserError as error:
            raise ApplicationError(f"Impostazioni non valide: {error}", 400) from error

    @staticmethod
    def _translate(error: ParserError) -> ApplicationError:
        """Traduz um erro do parser para a mensagem e o status que a tela mostra."""
        for kind, status, message in _FAILURES:
            if isinstance(error, kind):
                detail = f" ({error})" if isinstance(error, (InvalidInputError, ConfigurationError)) else ""
                if isinstance(error, ModelInvocationError) and error.__cause__ is not None:
                    detail = f": {str(error.__cause__)[:300]}"
                return ApplicationError(f"{message}{detail}".rstrip(".") + ".", status)
        return ApplicationError("Errore imprevisto del parser.", 500)


if __name__ == "__main__":
    from deep_agents.applications.parser.test.fakes import ScriptedModel, tool_reply

    SPEC = {"$fields": {"nome": {"type": "str", "description": "Nome"}, "eta": {"type": "int?"}}}

    def service(replies: list) -> tuple[ParserService, list]:
        """Monta um serviço cujo parser usa um modelo de roteiro."""
        made = []

        def factory(config: ParserConfig) -> TextParser:
            model = ScriptedModel(replies=replies)
            made.append(model)
            return TextParser(ParserConfig(model="openai:falso", max_attempts=config.max_attempts), model=model)

        return ParserService(factory), made

    ok, _ = service([tool_reply("Risultato", {"nome": "Ana", "eta": None})])
    answer = ok.run({"text": "Ana", "system_prompt": "Extraia.", "spec": SPEC, "model": "openai:falso"})
    assert answer["data"] == {"nome": "Ana", "eta": None}, answer
    assert set(answer["usage"]) == {"input", "output"} and answer["attempts"] == 1

    bad = [
        ({"text": "  ", "system_prompt": "x", "spec": SPEC}, 400),
        ({"text": "Ana", "system_prompt": " ", "spec": SPEC}, 400),
        ({"text": "Ana", "system_prompt": "x", "spec": {}}, 400),
        ({"text": "Ana", "system_prompt": "x", "spec": {"$fields": {"a": {"type": "inventado"}}}}, 400),
    ]
    for payload, status in bad:
        try:
            ok.run(payload)
        except ApplicationError as error:
            assert error.status == status, (payload, error.status)
        else:
            raise AssertionError(f"deveria levantar: {payload}")

    stuck, _ = service([tool_reply("Risultato", {})])
    try:
        stuck.run({"text": "Ana", "system_prompt": "x", "spec": SPEC, "retries": 1})
    except ApplicationError as error:
        assert error.status == 422, error.status
    else:
        raise AssertionError("o modelo que não acerta deveria falhar")

    options = ParserService().options()
    assert options["default_model"] in options["models"]
    print("service: ok")
