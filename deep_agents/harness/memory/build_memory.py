"""MemoryBuilder: fachada da memória de conversas (sessões para a CLI e resumo de contexto para o agente)."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from deepagents.middleware import SummarizationMiddleware

from deep_agents.harness.memory.storage.fake_vectorial import FakeVectorialDatabase
from deep_agents.harness.memory.storage.local_csv import LocalCSV
from deep_agents.harness.memory.storage.storage_memory import MemoryRepository, SessionInfo, StorageMemory
from deep_agents.harness.spec import MemorySettings

logger = logging.getLogger(__name__)

CSV_NAME = "local_database.csv"
_CHAT_ROLE = {"human": "user", "ai": "assistant"}  # papéis no formato de mensagens do chat


def _new_session_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


class MemoryBuilder:
    """Esconde da CLI qual storage é usado e cuida do histórico e da sessão atual.

    A memória é o histórico de mensagens de conversas (uma linha por mensagem, com o papel de quem
    falou: `human` ou `ai`), agrupadas por sessão. Uma instância tem uma sessão atual (`session_id`):
    começa nova e vazia, e pode ser trocada por `new_session()` ou `resume()`.
      - storage → `StorageMemory` (CSV ou vetorial fake, hoje; bancos reais depois)
      - sessão  → `session_id`, `message_count()`, `sessions()`, `history()`, `record_turn()`
      - resumo  → `summarization(model, backend, prompt)`, o único ponto em que o agente usa a memória

    Parâmetros: `settings` (banco e números do resumo), `data_dir` (pasta do CSV, dos nomes e das fixadas do agente)
    e `session_id` (omitido = sessão nova).
    """

    def __init__(self, settings: MemorySettings, data_dir: Path | str, session_id: str | None = None) -> None:
        self.settings = settings
        csv_path = Path(data_dir) / CSV_NAME
        self.storage = StorageMemory(self._resolve_database(settings.database, csv_path),
                                     self._beside(settings.database, csv_path, "session_titles.json"),
                                     self._beside(settings.database, csv_path, "session_stars.json"))
        self.session_id = session_id or self._unique_session_id()

    @staticmethod
    def _beside(database: str, csv_path: Path, name: str) -> Path | None:
        """Arquivo ao lado do CSV (nomes e fixadas); o vetorial fake vive em RAM, então eles também."""
        return csv_path.with_name(name) if database == "local_csv" else None

    @staticmethod
    def _resolve_database(database: str, csv_path: Path) -> MemoryRepository:
        """Escolhe o backend pelo nome. Para um banco novo: implementar `MemoryRepository` e registrar aqui."""
        if database == "local_csv":
            return LocalCSV(file_path=csv_path)
        if database == "fake_vectorial":
            return FakeVectorialDatabase()
        logger.error("tipo de banco de dados desconhecido: %s", database)
        raise ValueError(f"Tipo de banco de dados desconhecido: {database}")

    # ------------------------------------------------------------------ resumo
    def summarization(self, model: Any, backend: Any, prompt: str) -> SummarizationMiddleware:
        """Middleware que comprime o contexto: quando ele passa de `settings.trigger_tokens`, as mensagens antigas
        viram um resumo (guiado por `prompt`) e as `settings.keep_messages` mais recentes ficam intactas.
        O gatilho é por tokens, não por nº de mensagens: cada rodada de busca soma várias mensagens e um teto
        de mensagens disparava o resumo no meio da pesquisa.
        Passar este middleware a `create_deep_agent(middleware=[...])` substitui o resumo padrão do SDK."""
        return SummarizationMiddleware(
            model=model,
            backend=backend,
            summary_prompt=prompt,
            trigger=("tokens", self.settings.trigger_tokens),
            keep=("messages", self.settings.keep_messages),
            trim_tokens_to_summarize=self.settings.trim_tokens,
        )

    # ------------------------------------------------------------------ sessão
    def _unique_session_id(self) -> str:
        """ID por data/hora, com sufixo (-2, -3…) se já existir ou se for o da sessão atual."""
        taken = {s.id for s in self.sessions()} | {getattr(self, "session_id", None)}
        base = candidate = _new_session_id()
        n = 1
        while candidate in taken:
            n += 1
            candidate = f"{base}-{n}"
        return candidate

    def new_session(self) -> str:
        """Começa uma sessão nova, sem relação com as anteriores (que continuam salvas)."""
        self.session_id = self._unique_session_id()
        return self.session_id

    def resume(self, session_id: str) -> bool:
        """Torna `session_id` a sessão atual. False (sem mudar nada) se ela não existir."""
        if not any(s.id == session_id for s in self.sessions()):
            return False
        self.session_id = session_id
        return True

    def sessions(self) -> list[SessionInfo]:
        return self.storage.sessions()

    def rename_session(self, session_id: str, title: str) -> None:
        self.storage.rename_session(session_id, title)

    def star_session(self, session_id: str, starred: bool) -> None:
        """Fixa ou solta a sessão `session_id`."""
        try:
            self.storage.star_session(session_id, starred)
        except OSError:
            logger.exception("falha ao fixar a sessão %s", session_id)
            raise

    def replace_last_turn(self, user_text: str, ai_text: str) -> str:
        """Troca a última pergunta e resposta da sessão atual por `user_text` e `ai_text`.

        Grava a troca nova antes de apagar a antiga: se a gravação falhar, nada se perde."""
        try:
            old = [record.id for record in self.storage.get_messages(self.session_id)[-2:]]
            answer_id = self.record_turn(user_text, ai_text)
            self.storage.delete_messages(old)
            return answer_id
        except Exception:
            logger.exception("falha ao substituir o último turno da sessão %s", self.session_id)
            raise

    def delete_session(self, session_id: str) -> int:
        """Apaga a sessão e devolve quantas mensagens saíram. Se era a atual, abre uma nova vazia."""
        removed = self.storage.delete_session(session_id)
        if session_id == self.session_id:
            self.new_session()
        return removed

    def delete_all_sessions(self) -> int:
        """Apaga todas as sessões e abre uma nova vazia."""
        removed = self.storage.delete_all()
        self.new_session()
        return removed

    def message_count(self) -> int:
        return len(self.storage.get_messages(self.session_id))

    def history(self) -> list[dict[str, str]]:
        """Mensagens da sessão atual no formato do chat (`role` user/assistant), para retomar a conversa."""
        return [
            {"role": _CHAT_ROLE[m.role], "content": m.content}
            for m in self.storage.get_messages(self.session_id)
        ]

    def record_turn(self, user_text: str, ai_text: str) -> str:
        """Grava na sessão atual a mensagem do usuário e a resposta do agente. Devolve o ID da resposta."""
        self.storage.save_message(self.session_id, "human", user_text)
        return self.storage.save_message(self.session_id, "ai", ai_text).id
