"""Bases de conhecimento: o registro em `local_database/` e a indexação dos arquivos de cada uma.

O registro guarda só metadados; o texto vai para o namespace temporário do vector store. Apagar um arquivo
ou uma base apaga os vetores; se o vector store falhar, o registro sai mesmo assim (o namespace é descartável).

Como testar, na raiz do repositório (sem custo, sem rede: pasta temporária, FakeIndex e embedding falso):
    uv run python src/embedding/knowledge_base.py

Confere: criar, enviar, nome repetido, falha registrada, processamento interrompido, remover durante o envio e apagar.
Esperado na última linha: "knowledge_base: ok".
"""

import logging
import sys
import threading
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.embedding.config import (  # noqa: E402
    ACCEPTED_EXTENSIONS,
    BASE_ID_LENGTH,
    COLLECTION,
    DESCRIPTION_MAX_LENGTH,
    MAX_FILE_BYTES,
    NAME_MAX_LENGTH,
)
from src.embedding.errors import EmbeddingError, guarded  # noqa: E402
from src.embedding.pipeline import EmbeddingPipeline  # noqa: E402
from src.storage.base import Database  # noqa: E402

logger = logging.getLogger("embedding.KnowledgeBaseService")

INTERRUPTED = "Processing was interrupted. Upload the file again."


class KnowledgeBaseService:
    """Cria, lista, altera e apaga bases; envia e remove arquivos.

    Parâmetros:
        database: onde fica a coleção das bases.
        pipeline: indexa e apaga os arquivos no vector store.
        default_bases: bases padrão, somente leitura, já indexadas em namespace próprio.
    """

    def __init__(self, database: Database, pipeline: EmbeddingPipeline,
                 default_bases: tuple[dict[str, str], ...] = ()) -> None:
        """Guarda as dependências. Sem disco nem rede."""
        self._database = database
        self._pipeline = pipeline
        self._defaults = [{**{key: value for key, value in base.items() if key != "namespace"},
                           "createdAt": 0, "updatedAt": 0, "files": [], "readonly": True} for base in default_bases]
        self._lock = threading.RLock()
        self._running: set[tuple[str, str]] = set()

    @guarded
    def bases(self) -> list[dict[str, Any]]:
        """Todas as bases, as padrão primeiro."""
        with self._lock:
            return ([{**base, "files": []} for base in self._defaults]
                    + [self._view(base) for base in self._collection().find({})])

    @guarded
    def create(self, name: str, description: str = "") -> dict[str, Any]:
        """Cria uma base vazia com um id novo."""
        with self._lock:
            now = self._now()
            base = {"id": f"kb_{uuid.uuid4().hex[:BASE_ID_LENGTH]}", "name": self._check_name(name),
                    "description": str(description).strip()[:DESCRIPTION_MAX_LENGTH],
                    "createdAt": now, "updatedAt": now, "files": []}
            self._collection().insert(base)
            logger.info("knowledge base %s created", base["id"])
            return base

    @guarded
    def update(self, base_id: str, name: str, description: str = "") -> dict[str, Any]:
        """Muda nome e descrição."""
        with self._lock:
            base = self._require(base_id)
            base["name"] = self._check_name(name, base_id)
            base["description"] = str(description).strip()[:DESCRIPTION_MAX_LENGTH]
            self._save(base)
            return self._view(base)

    @guarded
    def delete(self, base_id: str) -> None:
        """Apaga a base e os vetores dos arquivos dela."""
        with self._lock:
            base = self._require(base_id)
            self._collection().delete({"id": base_id})
        for entry in base["files"]:
            self._drop_vectors(base_id, entry["id"])
        logger.info("knowledge base %s deleted", base_id)

    @guarded
    def delete_file(self, base_id: str, file_id: str) -> dict[str, Any]:
        """Tira o arquivo da base e apaga os vetores dele."""
        with self._lock:
            base = self._require(base_id)
            if self._entry(base, file_id) is None:
                raise EmbeddingError("File not found in this knowledge base.", 404)
            base["files"] = [entry for entry in base["files"] if entry["id"] != file_id]
            self._save(base)
        self._drop_vectors(base_id, file_id)
        return self._view(base)

    @guarded
    def add_file(self, base_id: str, name: str, data: bytes) -> Iterator[dict[str, Any]]:
        """Valida e registra o arquivo; o iterador devolvido o indexa, produzindo a entrada a cada etapa."""
        file_name = Path(str(name).replace("\\", "/")).name.strip()
        self._check_file(file_name, data)
        file_id = self._pipeline.file_id(data)
        with self._lock:
            base = self._require(base_id)
            others = [entry for entry in base["files"]
                      if self._view_entry(base_id, entry)["status"] != "failed"]
            if any(entry["id"] == file_id for entry in others) or (base_id, file_id) in self._running:
                raise EmbeddingError(f"“{file_name}”: this file is already in the base.", 409)
            if any(entry["name"].lower() == file_name.lower() for entry in others):
                raise EmbeddingError(f"“{file_name}”: a file with this name is already in the base.", 409)
            entry = {"id": file_id, "name": file_name, "ext": Path(file_name).suffix.lower().lstrip("."),
                     "size": len(data), "addedAt": self._now(), "status": "processing", "stage": "extracting",
                     "chunks": 0, "error": ""}
            base["files"] = [old for old in base["files"]
                             if old["id"] != file_id and old["name"].lower() != file_name.lower()] + [entry]
            self._save(base)
            self._running.add((base_id, file_id))
        return self._index(base_id, entry, data)

    def _index(self, base_id: str, entry: dict[str, Any], data: bytes) -> Iterator[dict[str, Any]]:
        """Roda a pipeline gravando cada etapa no registro."""
        key = (base_id, entry["id"])
        try:
            for stage, chunks in self._pipeline.run(base_id, entry["name"], data):
                status = "processed" if stage == "processed" else "processing"
                entry.update(status=status, stage=stage, chunks=chunks)
                if not self._record(base_id, entry):
                    if status == "processed":
                        self._drop_vectors(base_id, entry["id"])
                    entry.update(status="failed", error="Removed while processing.")
                    yield dict(entry)
                    return
                yield dict(entry)
        except Exception as error:
            message = error.message if isinstance(error, EmbeddingError) else "Unexpected error. Check the server log."
            logger.warning("indexing of %r failed: %s", entry["name"], message)
            entry.update(status="failed", error=message)
            self._record(base_id, entry)
            yield dict(entry)
        finally:
            self._running.discard(key)

    def _record(self, base_id: str, entry: dict[str, Any]) -> bool:
        """Grava a entrada do arquivo; False se a base ou o arquivo foram removidos."""
        try:
            with self._lock:
                base = self._collection().get(base_id)
                current = self._entry(base, entry["id"]) if base else None
                if current is None:
                    return False
                current.update(entry)
                self._save(base)
                return True
        except Exception:
            logger.exception("failed to record the progress of %r", entry.get("name"))
            return False

    def _drop_vectors(self, base_id: str, file_id: str) -> None:
        """Apaga os vetores sem deixar a falha impedir a remoção do registro."""
        try:
            self._pipeline.delete(base_id, file_id)
        except Exception:
            logger.warning("vectors of %s.%s were left in the temporary namespace", base_id, file_id)

    def _view(self, base: dict[str, Any]) -> dict[str, Any]:
        """Base como a tela a vê."""
        try:
            return {**base, "files": [self._view_entry(base["id"], entry) for entry in base["files"]]}
        except Exception:
            logger.exception("failed to read the knowledge base")
            raise

    def _view_entry(self, base_id: str, entry: dict[str, Any]) -> dict[str, Any]:
        """Um "processing" que ninguém está processando (servidor reiniciado) aparece como falha."""
        try:
            if entry["status"] == "processing" and (base_id, entry["id"]) not in self._running:
                return {**entry, "status": "failed", "error": INTERRUPTED}
            return dict(entry)
        except Exception:
            logger.exception("failed to read the file entry")
            raise

    def _collection(self):
        """Coleção das bases."""
        try:
            return self._database.collection(COLLECTION)
        except Exception:
            logger.exception("failed to open the collection %r", COLLECTION)
            raise

    @guarded
    def _require(self, base_id: str) -> dict[str, Any]:
        """A base do usuário; 403 se for padrão, 404 se não existir."""
        if any(base["id"] == base_id for base in self._defaults):
            raise EmbeddingError("Default knowledge bases cannot be changed.", 403)
        base = self._collection().get(base_id)
        if base is None:
            raise EmbeddingError("Knowledge base not found.", 404)
        return base

    @guarded
    def _save(self, base: dict[str, Any]) -> None:
        """Grava a base com a data de alteração."""
        base["updatedAt"] = self._now()
        self._collection().upsert(base["id"], base)

    @guarded
    def _check_name(self, name: str, base_id: str = "") -> str:
        """Nome obrigatório e sem repetição."""
        value = str(name).strip()[:NAME_MAX_LENGTH]
        if not value:
            raise EmbeddingError("Give the base a name.")
        if any(base["name"].lower() == value.lower() and base["id"] != base_id for base in [*self._defaults, *self._collection().find({})]):
            raise EmbeddingError("A knowledge base with this name already exists.", 409)
        return value

    @staticmethod
    @guarded
    def _check_file(name: str, data: bytes) -> None:
        """Tipo e tamanho aceitos."""
        if Path(name).suffix.lower().lstrip(".") not in ACCEPTED_EXTENSIONS:
            raise EmbeddingError(f"“{name}”: unsupported type. Use TXT, PDF, DOCX or CSV.", 415)
        if not data:
            raise EmbeddingError(f"“{name}”: the file is empty.")
        if len(data) >= MAX_FILE_BYTES:
            raise EmbeddingError(f"“{name}”: must be smaller than 50 MB.", 413)

    @staticmethod
    def _entry(base: dict[str, Any], file_id: str) -> dict[str, Any] | None:
        """A entrada do arquivo na base."""
        try:
            return next((entry for entry in base["files"] if entry["id"] == file_id), None)
        except Exception:
            logger.exception("failed to look up the file %s", file_id)
            raise

    @staticmethod
    def _now() -> int:
        """Agora em milissegundos, como a tela espera."""
        try:
            return int(time.time() * 1000)
        except Exception:
            logger.exception("failed to read the clock")
            raise


if __name__ == "__main__":
    import tempfile

    from langchain_core.embeddings import DeterministicFakeEmbedding

    from src.logging import LogManager
    from src.storage.local import LocalJsonDatabase
    from src.vector_store.pinecone.test.fakes import FakeIndex
    from src.vector_store.pinecone.vector_store import VectorStore

    LogManager().setup()
    for logger_name in ("embedding", "extract", "vector_store"):
        logging.getLogger(logger_name).setLevel(logging.CRITICAL)

    def expect(status: int, call) -> None:
        """Confere que call falha com o status."""
        try:
            call()
        except EmbeddingError as error:
            assert error.status == status, error.status
        else:
            raise AssertionError(f"expected {status}")

    with tempfile.TemporaryDirectory() as folder:
        fake = FakeIndex()
        pipeline = EmbeddingPipeline(
            lambda: VectorStore(fake, "ns", DeterministicFakeEmbedding(size=8), 8))
        service = KnowledgeBaseService(LocalJsonDatabase(folder), pipeline)
        base = service.create("Manual")
        expect(409, lambda: service.create("manual"))
        expect(415, lambda: service.add_file(base["id"], "a.exe", b"x"))

        events = list(service.add_file(base["id"], "a.txt", b"Pix em 2 dias."))
        assert [event["stage"] for event in events] == ["extracting", "chunking", "saving", "processed"]
        assert service.bases()[0]["files"][0]["status"] == "processed" and fake.data["ns"]
        expect(409, lambda: service.add_file(base["id"], "b.txt", b"Pix em 2 dias."))

        failed = list(service.add_file(base["id"], "empty.txt", b"  \n"))[-1]
        assert failed["status"] == "failed" and failed["error"]

        abandoned = service.add_file(base["id"], "c.txt", b"outro")
        next(abandoned)
        restarted = KnowledgeBaseService(LocalJsonDatabase(folder), pipeline)
        assert restarted.bases()[0]["files"][-1]["error"] == INTERRUPTED
        service.delete_file(base["id"], pipeline.file_id(b"outro"))
        assert list(abandoned)[-1]["status"] == "failed"

        service.delete_file(base["id"], pipeline.file_id(b"Pix em 2 dias."))
        assert not fake.data["ns"]
        list(service.add_file(base["id"], "a.txt", b"Pix em 2 dias."))
        service.delete(base["id"])
        assert service.bases() == [] and not fake.data["ns"]
    print("knowledge_base: ok")
