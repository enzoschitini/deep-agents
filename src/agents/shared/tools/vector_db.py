"""Busca semântica nas bases de conhecimento do usuário (namespace temporário do vector store).

Canal direto: arquivo, score e texto de cada trecho, para o modelo.
Canal lateral: kind="documents" com `{id, file_id, file_name, score}` de cada trecho.
O alcance vem do turno: só as bases marcadas no chat; sem marcação, não há conexão, embedding nem consulta.

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run --with pytest python -m pytest tests/test_vector_db_tool.py
"""

import logging
from collections.abc import Callable
from typing import Annotated

from pydantic import WithJsonSchema

from src.harness.toolkit.base import ToolGroup
from src.harness.toolkit.side_channel import SideChannel
from src.harness.toolkit.turn_scope import selected_knowledge_bases
from src.vector_store.pinecone.vector_store import VectorStore

MIN_RESULTS = 3
MAX_RESULTS = 10
TopK = Annotated[int, WithJsonSchema({"type": "integer", "minimum": MIN_RESULTS, "maximum": MAX_RESULTS})]
NO_BASE_SELECTED = ("Busca não executada: nenhuma base de conhecimento marcada no chat. Diga ao usuário para marcar "
                    "uma ou mais bases no botão + e não responda como se tivesse consultado a base.")

logger = logging.getLogger(__name__)


def open_knowledge_store() -> VectorStore:
    """VectorStore onde o Knowledge grava; o import é tardio para só conectar se a tool for usada."""
    try:
        from src.embedding.pipeline import open_pinecone_store

        return open_pinecone_store()
    except Exception:
        logger.warning("knowledge vector store unavailable", exc_info=logger.isEnabledFor(logging.DEBUG))
        raise


class VectorDbTools(ToolGroup):
    """Grupo com a tool `similarity_search`.

    Parâmetros:
        channel: canal lateral.
        open_store: devolve o VectorStore; chamado na primeira busca (padrão: o do Knowledge).
    """

    name = "vector_db"

    def __init__(self, channel: SideChannel, open_store: Callable[[], VectorStore] | None = None) -> None:
        """Guarda as dependências. Sem rede."""
        super().__init__(channel)
        self._open_store = open_store
        self._store: VectorStore | None = None

    def tools(self) -> dict[str, Callable]:
        """A tool oferecida ao agente."""
        return {"similarity_search": self.similarity_search}

    def similarity_search(self, query: str, k: TopK) -> str:
        """Busca por significado nas bases de conhecimento: os arquivos que o usuário subiu na tela Knowledge.

        Use para perguntas sobre o conteúdo desses arquivos. Só funciona quando o usuário marcou bases no chat, e a
        busca fica restrita a elas.

        Args:
            query: o que procurar, em linguagem natural.
            k: top K, a quantidade de trechos a trazer, de 3 a 10. Decida a cada busca conforme o pedido:
                3 ou 4 para algo pontual (um produto, um preço); 5 ou 6 para uma pergunta comum; 7 a 10 para
                comparar, listar vários itens ou ter um panorama.
        """
        k = max(MIN_RESULTS, min(k, MAX_RESULTS))
        try:
            bases = selected_knowledge_bases()
            if not bases:
                logger.info("similarity search skipped: no knowledge base selected")
                return NO_BASE_SELECTED
            records = self._get_store().search(query, k=k, filter={"knowledge_base_id": {"$in": bases}})
            self.publish("similarity_search", "documents", [
                {
                    "id": record.id,
                    "file_id": record.metadata.get("file_id", ""),
                    "file_name": record.metadata.get("file_name", ""),
                    "score": record.score,
                }
                for record in records
            ])
            if not records:
                return "Nenhum documento encontrado."
            return "\n\n".join(
                f"[{position}] {record.metadata.get('file_name', 'sem nome')} (score {record.score:.3f})\n"
                f"{record.text.strip()}"
                for position, record in enumerate(records, 1)
            )
        except Exception as error:
            logger.warning("similarity search failed: %s", type(error).__name__,
                           exc_info=logger.isEnabledFor(logging.DEBUG))
            return f"Erro na busca: {type(error).__name__}: {error}"

    def _get_store(self) -> VectorStore:
        """VectorStore aberto na primeira busca; se falhar, a próxima tenta de novo."""
        try:
            if self._store is None:
                self._store = (self._open_store or open_knowledge_store)()
            return self._store
        except Exception:
            logger.debug("failed to open the vector store", exc_info=True)
            raise
