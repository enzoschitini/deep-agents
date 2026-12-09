"""Rotas das bases de conhecimento: traduz o pedido HTTP para o `KnowledgeBaseService`.

Teste (sem custo, sem rede): `uv run python src/frontend/web/server/knowledge.py`; esperado "knowledge: ok".
"""

import logging
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any, BinaryIO

_RAIZ = Path(__file__).resolve().parents[4]
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from src.embedding.config import MAX_FILE_BYTES  # noqa: E402
from src.embedding.errors import EmbeddingError, guarded  # noqa: E402
from src.embedding.knowledge_base import KnowledgeBaseService  # noqa: E402
from src.embedding.pipeline import EmbeddingPipeline  # noqa: E402
from src.storage.factory import Storage, StorageSettings  # noqa: E402

logger = logging.getLogger(__name__)

SERVICE = KnowledgeBaseService(Storage.open(StorageSettings()).database, EmbeddingPipeline())


@guarded
def list_bases() -> dict[str, Any]:
    """Resposta de `GET /api/knowledge/bases`."""
    return {"bases": SERVICE.bases()}


@guarded
def change(route: list[str], body: dict[str, Any]) -> dict[str, Any]:
    """Os POSTs em JSON. route: o que vem depois de `/api/knowledge/bases`."""
    match route:
        case []:
            return SERVICE.create(body.get("name", ""), body.get("description", ""))
        case [base_id, "update"]:
            return SERVICE.update(base_id, body.get("name", ""), body.get("description", ""))
        case [base_id, "delete"]:
            SERVICE.delete(base_id)
            return {"deleted": True}
        case [base_id, "files", file_id, "delete"]:
            return SERVICE.delete_file(base_id, file_id)
        case _:
            raise EmbeddingError("not found", 404)


@guarded
def upload(base_id: str, name: str, length: int, stream: BinaryIO) -> Iterator[dict[str, Any]]:
    """Lê o arquivo do pedido e devolve os eventos da indexação."""
    if length >= MAX_FILE_BYTES:
        raise EmbeddingError("The file must be smaller than 50 MB.", 413)
    return ({"stage": entry["stage"], "file": entry} for entry in SERVICE.add_file(base_id, name, stream.read(length)))


if __name__ == "__main__":
    for route, status in ((["x", "y"], 404), (["kb_missing", "delete"], 404)):
        try:
            change(route, {})
        except EmbeddingError as error:
            assert error.status == status
        else:
            raise AssertionError(f"{route} should fail")
    print("knowledge: ok")
