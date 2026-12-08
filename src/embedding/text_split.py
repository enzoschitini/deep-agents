"""Quebra de Markdown em chunks: por títulos e depois por tamanho (em caracteres). Sem modelo de embedding nem tokenizer.

Como testar, na raiz do repositório:
    uv run python src/embedding/text_split.py
    $env:DEEP_AGENTS_LOG_LEVEL="INFO"; uv run python src/embedding/text_split.py   (mostra os logs das etapas)

Confere: o manual de exemplo é cortado nas seções de título, as seções grandes são subdivididas por tamanho,
todo chunk respeita CHUNK_SIZE e guarda o caminho de títulos. Mostra cada chunk e um chunk com contexto.
Esperado na última linha: "text_split: ok". Sem custo de API.
"""

import logging
import sys
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.embedding.config import (  # noqa: E402
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    HEADERS_TO_SPLIT_ON,
    HEADING_SEPARATOR,
    STRIP_HEADERS,
)
from src.logging import LogManager  # noqa: E402

logger = logging.getLogger("embedding.MarkdownChunker")


class MarkdownChunker:
    """Quebra Markdown em chunks: primeiro por títulos, depois por tamanho, guardando os títulos nos metadados.

    Parâmetros:
        chunk_size: tamanho máximo do chunk em caracteres.
        chunk_overlap: caracteres repetidos entre chunks seguidos da mesma seção.
        headers: pares (marcador markdown, chave do metadado), ex.: ("##", "h2").
        strip_headers: se True, o título fica só nos metadados.
    """

    def __init__(
        self,
        chunk_size: int = CHUNK_SIZE,
        chunk_overlap: int = CHUNK_OVERLAP,
        headers: tuple[tuple[str, str], ...] = HEADERS_TO_SPLIT_ON,
        strip_headers: bool = STRIP_HEADERS,
    ) -> None:
        """Monta os dois splitters com os ajustes recebidos."""
        try:
            self.chunk_size = chunk_size
            self.heading_keys = tuple(key for _, key in headers)
            self._by_heading = MarkdownHeaderTextSplitter(
                headers_to_split_on=list(headers),
                strip_headers=strip_headers,
            )
            self._by_size = RecursiveCharacterTextSplitter(
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )
        except Exception:
            logger.exception("failed to build the splitters (size=%s, overlap=%s)", chunk_size, chunk_overlap)
            raise

    def split_by_headings(self, markdown: str) -> list[Document]:
        """Um documento por seção de título, com os títulos nos metadados."""
        try:
            sections = self._by_heading.split_text(markdown)
            logger.info("by headings: %d sections", len(sections))
            return sections
        except Exception:
            logger.exception("failed to split by headings")
            raise

    def split_by_size(self, sections: list[Document]) -> list[Document]:
        """Subdivide as seções maiores que chunk_size, mantendo os metadados."""
        try:
            chunks = self._by_size.split_documents(sections)
            logger.info("by size: %d chunks (limit %d characters)", len(chunks), self.chunk_size)
            return chunks
        except Exception:
            logger.exception("failed to split by size")
            raise

    def split(self, markdown: str) -> list[Document]:
        """Fluxo completo: títulos primeiro, depois tamanho."""
        try:
            return self.split_by_size(self.split_by_headings(markdown))
        except Exception:
            logger.exception("failed to chunk the markdown")
            raise

    def heading_path(self, chunk: Document) -> str:
        """Caminho de títulos do chunk, ex.: 'Trocas e devoluções > Prazos de reembolso'."""
        try:
            return HEADING_SEPARATOR.join(chunk.metadata[key] for key in self.heading_keys if key in chunk.metadata)
        except Exception:
            logger.exception("failed to build the heading path")
            raise

    def with_context(self, chunk: Document) -> str:
        """Texto do chunk com o caminho de títulos na frente (a versão que vai para o embedding)."""
        try:
            path = self.heading_path(chunk)
            return f"{path}\n{chunk.page_content}" if path else chunk.page_content
        except Exception:
            logger.exception("failed to build the chunk with context")
            raise


if __name__ == "__main__":
    LogManager().setup()

    SAMPLE_MARKDOWN = """\
# Manual de Atendimento ao Cliente

Este manual descreve como a equipe da Loja Maré atende clientes, trata reclamações e
processa trocas e devoluções. Ele vale para todos os canais: loja física, site e WhatsApp.

## Canais de atendimento

O atendimento funciona de segunda a sexta, das 8h às 18h, e aos sábados, das 8h às 12h.
Fora desse horário, as mensagens são respondidas no próximo dia útil.

### WhatsApp

O WhatsApp é o canal mais usado. O prazo de primeira resposta é de até 15 minutos em horário
comercial. Toda conversa deve ser registrada no sistema com o número do pedido.

### Telefone e e-mail

O telefone atende chamadas urgentes sobre entregas atrasadas. O e-mail é indicado para
assuntos que exigem anexos, como notas fiscais e fotos de produtos com defeito. O prazo de
resposta por e-mail é de até 24 horas.

## Trocas e devoluções

O cliente pode pedir a troca ou a devolução em até 30 dias corridos após o recebimento.
O produto precisa estar sem uso, com etiqueta e na embalagem original. Em caso de defeito de
fabricação, o prazo sobe para 90 dias, e o frete de volta é pago pela loja.

### Prazos de reembolso

| Forma de pagamento | Prazo de reembolso |
|---|---|
| Pix | 2 dias úteis |
| Cartão de crédito | até 2 faturas |
| Boleto | 10 dias úteis |

Reembolsos acima de R$ 500 precisam da aprovação do gerente de atendimento antes de serem
liberados. A Loja Maré nunca reembolsa em dinheiro vivo pedidos feitos pelo site.

## Reclamações

Toda reclamação recebe um número de protocolo. O objetivo é resolver em até 5 dias úteis.
Casos que passam desse prazo são escalados para a coordenação, que entra em contato com o
cliente em até 24 horas para oferecer uma solução.
"""

    chunker = MarkdownChunker()
    chunks = chunker.split(SAMPLE_MARKDOWN)

    print("=" * 70)
    for index, chunk in enumerate(chunks):
        print(f"CHUNK {index}  |  {len(chunk.page_content)} characters")
        print(f"section : {chunker.heading_path(chunk)}")
        print("-" * 70)
        print(chunk.page_content)
        print("=" * 70)

    print("\nChunk with context (chunk 5):\n")
    print(chunker.with_context(chunks[5]))

    assert len(chunker.split_by_headings(SAMPLE_MARKDOWN)) == 7
    assert all(len(chunk.page_content) <= CHUNK_SIZE for chunk in chunks)
    assert all(chunker.heading_path(chunk) for chunk in chunks)
    assert chunker.with_context(chunks[5]).startswith(chunker.heading_path(chunks[5]))
    print("\ntext_split: ok")
