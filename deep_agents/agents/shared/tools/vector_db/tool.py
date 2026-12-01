"""
Busca semântica nos documentos do banco vetorial (Pinecone), usando o `PineconeRetriever`.

Canal direto: arquivo, score e texto de cada trecho, para o modelo.
Canal lateral: kind="documents" com `{id, file_id, file_name, score}` de cada trecho.
"""
from typing import Annotated, Any, Callable

from pydantic import WithJsonSchema

from deep_agents.harness.toolkit.side_channel import SideChannel
from deep_agents.harness.toolkit.base import ToolGroup

# faixa do top K: o modelo escolhe a cada busca (o teto limita o que entra no contexto dele)
MIN_RESULTS = 3
MAX_RESULTS = 10
# o modelo vê a faixa no schema, mas um valor fora dela não rejeita a chamada: a tool ajusta
TopK = Annotated[int, WithJsonSchema({"type": "integer", "minimum": MIN_RESULTS, "maximum": MAX_RESULTS})]


class VectorDbTools(ToolGroup):
    name = "vector_db"

    def __init__(self, channel: SideChannel, retriever: Any | None = None) -> None:
        """`retriever` permite injetar um retriever nos testes; por padrão cria um `PineconeRetriever`."""
        super().__init__(channel)
        self._retriever = retriever

    def _get_retriever(self) -> Any:
        if self._retriever is None:
            # import tardio: só conecta ao Pinecone (e exige as chaves) se a tool for usada
            from deep_agents.agents.shared.tools.vector_db.pinecone_retriever import PineconeRetriever

            self._retriever = PineconeRetriever()
        return self._retriever

    def tools(self) -> dict[str, Callable]:
        return {"similarity_search": self.similarity_search}

    def similarity_search(self, query: str, k: TopK) -> str:
        """Busca por significado nos documentos internos (catálogos e arquivos indexados no banco vetorial).

        Use para perguntas sobre o conteúdo desses documentos, como produtos, preços e descrições.

        Args:
            query: o que procurar, em linguagem natural.
            k: top K, a quantidade de trechos a trazer, de 3 a 10. Decida a cada busca conforme o pedido:
                3 ou 4 para algo pontual (um produto, um preço); 5 ou 6 para uma pergunta comum; 7 a 10 para
                comparar, listar vários itens ou ter um panorama.
        """
        k = max(MIN_RESULTS, min(k, MAX_RESULTS))
        try:
            documents = self._get_retriever().similarity_search(query, k=k)
        except Exception as e:  # falha do banco não derruba o turno: o modelo recebe o erro e decide
            return f"Erro na busca: {type(e).__name__}: {e}"

        self.publish("similarity_search", "documents", [
            {
                "id": d["id"],
                "file_id": d["metadata"].get("file_id", ""),
                "file_name": d["metadata"].get("file_name", ""),
                "score": d["score"],
            }
            for d in documents
        ])
        if not documents:
            return "Nenhum documento encontrado."
        # os PDFs quebram o texto quase palavra a palavra: juntar economiza tokens
        return "\n\n".join(
            f"[{i}] {d['metadata'].get('file_name', 'sem nome')} (score {d['score']:.3f})\n"
            f"{' '.join(d['text'].split())}"
            for i, d in enumerate(documents, 1)
        )
