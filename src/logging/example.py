"""Exemplo do módulo de logs: simula o processamento de alguns documentos, sem processar nada de verdade.

Como rodar, na raiz do repositório (sem custo, sem rede), ou pelo botão Play:
    uv run python src/logging/example.py

O que aparece: a capa e os logs de três "serviços" (ingestão, modelo, armazenamento).
Sem a variável, só WARN, ERROR e CRIT. Para ver tudo:
    $env:DEEP_AGENTS_LOG_LEVEL="INFO";  uv run python src/logging/example.py     (PowerShell)
    $env:DEEP_AGENTS_LOG_LEVEL="DEBUG"; uv run python src/logging/example.py
    Remove-Item Env:DEEP_AGENTS_LOG_LEVEL                                         (volta ao padrão)
Esperado na última linha: o resumo "processing finished".
"""

import logging
import random
import sys
import time
from dataclasses import dataclass
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.logging import Banner, LogManager  # noqa: E402

ingest_log = logging.getLogger("example.ingest")
model_log = logging.getLogger("example.model")
storage_log = logging.getLogger("example.storage")
pipeline_log = logging.getLogger("example.pipeline")

DOCUMENTS = ["contract.pdf", "q3_report.docx", "sales_sheet.xlsx", "corrupted_file.pdf", "manual.md"]


class SimulatedFailure(Exception):
    """Falha fingida de um passo. Parâmetros: a mensagem."""


@dataclass
class Summary:
    """Contagem do processamento. ok: documentos concluídos; failed: documentos com erro."""

    ok: int = 0
    failed: int = 0


class FakePipeline:
    """Finge ler, analisar e salvar documentos, logando cada passo. delay: pausa entre passos, em segundos."""

    def __init__(self, delay: float = 0.25) -> None:
        """Guarda a pausa e fixa a semente, para a simulação sair igual a cada execução."""
        self._delay = delay
        self._random = random.Random(42)

    def run(self, documents: list[str]) -> Summary:
        """Processa documents um a um; a falha de um não interrompe os outros."""
        summary = Summary()
        pipeline_log.info("starting to process %d documents", len(documents))
        for position, name in enumerate(documents, start=1):
            pipeline_log.debug("document %d/%d: %s", position, len(documents), name)
            try:
                self._process(name)
                summary.ok += 1
            except SimulatedFailure as error:
                summary.failed += 1
                pipeline_log.error("document %s skipped", name, exc_info=error)
            except Exception:
                summary.failed += 1
                pipeline_log.exception("unexpected error in document %s", name)
        return summary

    def _process(self, name: str) -> None:
        """Os três passos de um documento: ler, analisar e salvar."""
        pages = self._read(name)
        tokens = self._analyze(name, pages)
        self._save(name, tokens)

    def _read(self, name: str) -> int:
        """Finge ler name e devolve o número de páginas."""
        time.sleep(self._delay)
        if "corrupted" in name:
            raise SimulatedFailure("the file cannot be opened (invalid header)")
        pages = self._random.randint(1, 40)
        ingest_log.info("%s read: %d pages", name, pages)
        ingest_log.debug("detected encoding: utf-8; size: %d KB", pages * 37)
        return pages

    def _analyze(self, name: str, pages: int) -> int:
        """Finge mandar name ao modelo e devolve os tokens usados."""
        time.sleep(self._delay)
        tokens = pages * 850
        model_log.debug("prompt built: %d messages, %d tokens", 3, tokens)
        if pages > 15:
            model_log.warning("%s is large (%d pages): slow response, 12.4 s", name, pages)
        if name.endswith(".xlsx"):
            try:
                {}["total_column"]
            except KeyError:
                model_log.exception("sheet %s is missing the expected column; continuing without the total", name)
        model_log.info("%s analyzed: %d tokens", name, tokens)
        return tokens

    def _save(self, name: str, tokens: int) -> None:
        """Finge salvar o resultado de name."""
        time.sleep(self._delay)
        if name.endswith(".md"):
            storage_log.warning("attempt 1 to save %s failed [timeout]; retrying", name)
        storage_log.info("%s saved (%d tokens) to results/%s.json", name, tokens, Path(name).stem)


def main() -> None:
    """Liga os logs, mostra a capa e roda a simulação."""
    logs = LogManager()
    level = logs.setup()
    logs.show_banner(Banner("Deep Agents", subtitle="logging example · simulated document processing", version="0.1.0",
                            details={"documents": str(len(DOCUMENTS)), "logs": level}))
    try:
        summary = FakePipeline().run(DOCUMENTS)
    except Exception:
        pipeline_log.critical("the simulation stopped unexpectedly", exc_info=True)
        raise SystemExit(1)
    if summary.failed:
        pipeline_log.warning("%d document(s) failed", summary.failed)
    pipeline_log.critical("CRIT level example: just to show the color (nothing actually went down)")
    print(f"processing finished: {summary.ok} ok, {summary.failed} failed")


if __name__ == "__main__":
    main()
