"""Simulação simples do fluxo de embedding: arquivo -> Markdown -> chunks -> Pinecone, com alguns metadados.

Não é código de produção: serve para ver o fluxo inteiro funcionando de ponta a ponta.
    1. FileContentExtractor lê o arquivo e devolve Markdown (o conversor é escolhido pela extensão);
    2. MarkdownChunker quebra o Markdown por títulos e por tamanho;
    3. VectorStore.write_document vetoriza os chunks e grava no namespace.
O file_id é o SHA-256 do conteúdo do arquivo (16 primeiros hex): o mesmo arquivo gravado de novo substitui o anterior.
Metadados de cada chunk: file_id, file_name, file_extension e os títulos da seção (h1, h2, h3).

Como testar, na raiz do repositório:
    uv run python src/embedding/teste.py --offline              # sem rede nem custo (FakeIndex + embedding falso)
    uv run python src/embedding/teste.py                        # manual_api_rastreamento.md no Pinecone real
    uv run python src/embedding/teste.py ARQUIVO [ARQUIVO ...]  # seus arquivos
    uv run python src/embedding/teste.py --clean                # apaga o namespace no fim
    uv run python src/embedding/teste.py --namespace NOME       # padrão: teste-embedding
    $env:DEEP_AGENTS_LOG_LEVEL="INFO"; uv run python src/embedding/teste.py   (mostra os logs das etapas)

Sem --offline precisa de PINECONE_API_KEY e OPENAI_API_KEY no .env e gasta embedding da OpenAI (centavos para os
arquivos de exemplo; evite o pedidos_2025.csv, que vira milhares de chunks).
"""

import argparse
import hashlib
import sys
from io import BytesIO
from pathlib import Path

from langchain_core.documents import Document

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.embedding.text_split import MarkdownChunker  # noqa: E402
from src.extract.extractor import FileContentExtractor  # noqa: E402
from src.logging import LogManager  # noqa: E402
from src.vector_store.pinecone.vector_store import VectorStore  # noqa: E402

DEFAULT_FILE = _ROOT / "src" / "extract" / "files_from_test" / "manual_api_rastreamento.md"
DEFAULT_NAMESPACE = "teste-embedding"
FILE_ID_LENGTH = 16
OFFLINE_DIMENSION = 64


def file_id(data: bytes) -> str:
    """Id do arquivo: começo do SHA-256 do conteúdo (mesmo conteúdo, mesmo id)."""
    return hashlib.sha256(data).hexdigest()[:FILE_ID_LENGTH]


def build_chunks(path: Path, chunker: MarkdownChunker) -> tuple[str, list[Document], dict[str, str]]:
    """Extrai o Markdown do arquivo e quebra em chunks; devolve (file_id, chunks, metadados do arquivo)."""
    data = path.read_bytes()
    extension = path.suffix.lower().lstrip(".")
    markdown = FileContentExtractor(BytesIO(data), extension).extract()["file_content"]
    sections = chunker.split(markdown)
    # O texto vetorizado leva o caminho de títulos na frente, para o chunk não perder o contexto.
    chunks = [Document(page_content=chunker.with_context(chunk), metadata=dict(chunk.metadata)) for chunk in sections]
    metadata = {"file_id": file_id(data), "file_name": path.name, "file_extension": extension}
    print(f"{path.name}: {len(data):,} bytes -> {len(markdown):,} caracteres de Markdown -> {len(chunks)} chunks")
    return metadata["file_id"], chunks, metadata


def open_store(namespace: str, offline: bool) -> tuple[VectorStore, object | None]:
    """VectorStore do namespace; offline usa o FakeIndex e um embedding determinístico. Devolve também o manager."""
    if offline:
        from langchain_core.embeddings import DeterministicFakeEmbedding

        from src.vector_store.pinecone.test.fakes import FakeIndex

        store = VectorStore(FakeIndex(), namespace, DeterministicFakeEmbedding(size=OFFLINE_DIMENSION),
                            OFFLINE_DIMENSION)
        return store, None
    from src.vector_store.pinecone.index_manager import PineconeIndexManager
    from src.vector_store.pinecone.pinecone_client import PineconeClient
    from src.vector_store.pinecone.vector_store_manager import (
        PineconeVectorStoreManager,
    )

    client = PineconeClient()
    stores = PineconeVectorStoreManager(client, PineconeIndexManager(client))
    return stores.open(namespace), stores


def run(files: list[Path], namespace: str, offline: bool, clean: bool) -> None:
    """Grava cada arquivo, mostra o primeiro chunk gravado e, com clean, apaga o namespace no fim."""
    chunker = MarkdownChunker()
    store, stores = open_store(namespace, offline)
    print(f"namespace: {namespace!r} ({'offline' if offline else 'Pinecone real'})\n")
    try:
        for path in files:
            document_id, chunks, metadata = build_chunks(path, chunker)
            result = store.write_document(document_id, chunks, metadata)
            print(f"  gravado: file_id={result.document_id} chunks={result.written} "
                  f"removidos da versão anterior={result.removed}")
            if offline:  # no Pinecone real a leitura logo depois da gravação pode ainda não ver os vetores
                first = store.get_document(document_id)[0]
                print(f"  1º chunk: id={first.id}\n  metadados: {first.metadata}\n  texto: {first.text[:120]!r}\n")
    finally:
        if clean and stores is not None:
            stores.delete_namespace(namespace)
            print(f"namespace {namespace!r} apagado")


def main(argv: list[str] | None = None) -> None:
    """Lê os argumentos, liga os logs e roda a simulação."""
    parser = argparse.ArgumentParser(description="Simula o fluxo de embedding: extrair, quebrar e gravar no Pinecone.")
    parser.add_argument("files", nargs="*", type=Path, default=[DEFAULT_FILE], help="arquivos a gravar")
    parser.add_argument("--namespace", default=DEFAULT_NAMESPACE, help=f"padrão: {DEFAULT_NAMESPACE}")
    parser.add_argument("--offline", action="store_true", help="sem rede nem custo (FakeIndex + embedding falso)")
    parser.add_argument("--clean", action="store_true", help="apaga o namespace no fim (só no Pinecone real)")
    args = parser.parse_args(argv)
    LogManager().setup()
    run(args.files, args.namespace, args.offline, args.clean)


if __name__ == "__main__":
    main()
