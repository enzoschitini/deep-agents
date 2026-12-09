"""Pinecone de mentira, em memória, para testar o vector store sem rede nem custo.

FakeIndex imita os métodos do handle de índice do SDK que o módulo usa (upsert, list_paginated, fetch, delete,
update, query, describe_index_stats, delete_namespace) e devolve objetos com os mesmos atributos. Como o Pinecone,
guarda números como float. fail_on injeta uma falha na N-ésima chamada de um método.
FakeClient e FakeIndexManager servem ao PineconeVectorStoreManager.

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run python src/vector_store/pinecone/test/fakes.py

Confere: list_paginated por prefixo em páginas, filtros ($eq, $gte, $lt, $in, $and, $or), números como float e
fail_on. Esperado na última linha: "fakes: ok".
"""

import math
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

_ROOT = Path(__file__).resolve().parents[4]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from pinecone.exceptions import PineconeApiException  # noqa: E402

from src.vector_store.pinecone.records import IndexInfo  # noqa: E402


class FakeIndex:
    """Índice em memória: {namespace: {id: (valores, metadados)}}.

    Parâmetros:
        page_size_cap: maior página que list_paginated devolve (o Pinecone limita a 100).
    """

    def __init__(self, page_size_cap: int = 100) -> None:
        """Começa vazio, sem falhas programadas."""
        self.data: dict[str, dict[str, tuple[list[float], dict[str, Any]]]] = {}
        self.calls: dict[str, int] = {}
        self._failures: dict[str, dict[int, BaseException]] = {}
        self._page_size_cap = page_size_cap

    def fail_on(self, method: str, call: int, error: BaseException | None = None) -> None:
        """Faz a call-ésima chamada (contando a partir de agora, começando em 1) de method levantar error (503)."""
        done = self.calls.get(method, 0)
        self._failures.setdefault(method, {})[done + call] = error or PineconeApiException(
            status=503, reason="Service Unavailable"
        )

    def upsert(self, vectors: Sequence[Mapping[str, Any]], namespace: str = "", batch_size: int | None = None,
               show_progress: bool = True) -> SimpleNamespace:
        """Grava ou substitui cada vetor {id, values, metadata}."""
        self._tick("upsert")
        store = self.data.setdefault(namespace, {})
        for vector in vectors:
            store[vector["id"]] = (list(vector["values"]), _as_pinecone(vector.get("metadata") or {}))
        return SimpleNamespace(upserted_count=len(vectors))

    def list_paginated(self, prefix: str | None = None, limit: int | None = None,
                       pagination_token: str | None = None, namespace: str = "") -> SimpleNamespace:
        """Ids com o prefixo, ordenados, em páginas; o token é a posição da próxima página."""
        self._tick("list_paginated")
        ids = sorted(i for i in self.data.get(namespace, {}) if i.startswith(prefix or ""))
        start = int(pagination_token or 0)
        size = min(limit or self._page_size_cap, self._page_size_cap)
        page = ids[start:start + size]
        following = start + size
        pagination = SimpleNamespace(next=str(following)) if following < len(ids) else None
        return SimpleNamespace(vectors=[SimpleNamespace(id=i) for i in page], pagination=pagination)

    def fetch(self, ids: list[str], namespace: str = "") -> SimpleNamespace:
        """Vetores existentes entre ids."""
        self._tick("fetch")
        store = self.data.get(namespace, {})
        found = {i: SimpleNamespace(id=i, values=store[i][0], metadata=dict(store[i][1])) for i in ids if i in store}
        return SimpleNamespace(namespace=namespace, vectors=found)

    def delete(self, ids: list[str] | None = None, namespace: str = "") -> dict:
        """Apaga ids (os que não existem são ignorados, como no Pinecone)."""
        self._tick("delete")
        store = self.data.get(namespace, {})
        for vector_id in ids or []:
            store.pop(vector_id, None)
        return {}

    def update(self, id: str, set_metadata: Mapping[str, Any] | None = None, namespace: str = "") -> dict:
        """Junta set_metadata aos metadados do vetor (as outras chaves ficam)."""
        self._tick("update")
        store = self.data.get(namespace, {})
        if id in store:
            values, metadata = store[id]
            store[id] = (values, {**metadata, **_as_pinecone(set_metadata or {})})
        return {}

    def query(self, top_k: int, vector: list[float], namespace: str = "", filter: Mapping[str, Any] | None = None,
              include_metadata: bool = False) -> SimpleNamespace:
        """Os top_k mais parecidos (cosseno) entre os que passam no filtro."""
        self._tick("query")
        matches = []
        for vector_id, (values, metadata) in self.data.get(namespace, {}).items():
            if filter and not _matches(metadata, filter):
                continue
            matches.append(SimpleNamespace(id=vector_id, score=_cosine(vector, values),
                                           metadata=dict(metadata) if include_metadata else None))
        matches.sort(key=lambda match: match.score, reverse=True)
        return SimpleNamespace(matches=matches[:top_k], namespace=namespace)

    def describe_index_stats(self) -> SimpleNamespace:
        """Total de vetores por namespace (namespaces vazios somem, como no Pinecone)."""
        self._tick("describe_index_stats")
        namespaces = {name: SimpleNamespace(vector_count=len(store)) for name, store in self.data.items() if store}
        return SimpleNamespace(namespaces=namespaces, total_vector_count=sum(len(s) for s in self.data.values()))

    def delete_namespace(self, namespace: str) -> dict:
        """Apaga o namespace inteiro."""
        self._tick("delete_namespace")
        self.data.pop(namespace, None)
        return {}

    def _tick(self, method: str) -> None:
        """Conta a chamada e levanta a falha programada para ela, se houver."""
        self.calls[method] = self.calls.get(method, 0) + 1
        error = self._failures.get(method, {}).pop(self.calls[method], None)
        if error is not None:
            raise error


class FakeClient:
    """Imita PineconeClient: um índice padrão e handles de FakeIndex. Parâmetros: index_name, index (opcional)."""

    def __init__(self, index_name: str = "fake-index", index: FakeIndex | None = None) -> None:
        """Guarda o nome e o índice falso."""
        self.index_name = index_name
        self.fake_index = index or FakeIndex()

    def index(self, index_name: str | None = None) -> FakeIndex:
        """O mesmo FakeIndex para qualquer nome."""
        return self.fake_index


class FakeIndexManager:
    """Imita PineconeIndexManager.describe_index com uma descrição fixa. Parâmetros: info (None = não existe)."""

    def __init__(self, info: IndexInfo | None) -> None:
        """Guarda a descrição que será devolvida."""
        self.info = info

    def describe_index(self, name: str) -> IndexInfo | None:
        """A descrição fixa, para qualquer nome."""
        return self.info


def _as_pinecone(metadata: Mapping[str, Any]) -> dict[str, Any]:
    """Metadados como o Pinecone devolve: todo número vira float."""
    converted = {}
    for key, value in metadata.items():
        if isinstance(value, int | float) and not isinstance(value, bool):
            value = float(value)
        converted[key] = list(value) if isinstance(value, list | tuple) else value
    return converted


def _cosine(left: Sequence[float], right: Sequence[float]) -> float:
    """Similaridade de cosseno (0 para vetor nulo)."""
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    norm = math.sqrt(sum(a * a for a in left)) * math.sqrt(sum(b * b for b in right))
    return dot / norm if norm else 0.0


def _matches(metadata: Mapping[str, Any], filter: Mapping[str, Any]) -> bool:
    """Avalia um filtro do Pinecone ($and, $or e operadores por campo; valor solto = $eq)."""
    for key, condition in filter.items():
        if key == "$and":
            if not all(_matches(metadata, part) for part in condition):
                return False
        elif key == "$or":
            if not any(_matches(metadata, part) for part in condition):
                return False
        else:
            operators = condition if isinstance(condition, Mapping) else {"$eq": condition}
            if not all(_compare(metadata, key, op, expected) for op, expected in operators.items()):
                return False
    return True


def _compare(metadata: Mapping[str, Any], key: str, operator: str, expected: Any) -> bool:
    """Um operador de campo do Pinecone; operador desconhecido é erro 400, como no serviço."""
    present = key in metadata
    value = metadata.get(key)
    values = value if isinstance(value, list) else [value]
    match operator:
        case "$exists":
            return present == bool(expected)
        case "$eq":
            return present and expected in values
        case "$ne":
            return expected not in values
        case "$in":
            return present and any(item in expected for item in values)
        case "$nin":
            return not any(item in expected for item in values)
        case "$gt" | "$gte" | "$lt" | "$lte":
            if not isinstance(value, int | float) or isinstance(value, bool):
                return False
            return {"$gt": value > expected, "$gte": value >= expected,
                    "$lt": value < expected, "$lte": value <= expected}[operator]
    raise PineconeApiException(status=400, reason=f"unknown operator {operator}")


if __name__ == "__main__":
    index = FakeIndex(page_size_cap=3)
    index.upsert([{"id": f"doc#1#{n:05d}", "values": [1.0, float(n)], "metadata": {"n": n, "kind": "a" if n % 2 else "b"}}
                  for n in range(7)], namespace="ns")
    index.upsert([{"id": "doc10#1#00000", "values": [0.0, 1.0], "metadata": {"n": 99}}], namespace="ns")

    pages, token = [], None
    while True:
        page = index.list_paginated(prefix="doc#", limit=100, pagination_token=token, namespace="ns")
        pages.append([vector.id for vector in page.vectors])
        token = page.pagination.next if page.pagination else None
        if not token:
            break
    assert [len(page) for page in pages] == [3, 3, 1]
    assert "doc10#1#00000" not in [vector_id for page in pages for vector_id in page]

    assert index.fetch(["doc#1#00002"], namespace="ns").vectors["doc#1#00002"].metadata["n"] == 2.0
    hits = index.query(top_k=10, vector=[1.0, 0.0], namespace="ns", include_metadata=True,
                       filter={"$and": [{"n": {"$gte": 2, "$lt": 5}}, {"$or": [{"kind": "a"}, {"kind": {"$in": ["b"]}}]}]})
    assert sorted(match.metadata["n"] for match in hits.matches) == [2.0, 3.0, 4.0]
    index.update(id="doc#1#00000", set_metadata={"status": "ok"}, namespace="ns")
    assert index.fetch(["doc#1#00000"], namespace="ns").vectors["doc#1#00000"].metadata["status"] == "ok"

    index.fail_on("delete", 2)
    index.delete(ids=["doc#1#00000"], namespace="ns")
    try:
        index.delete(ids=["doc#1#00001"], namespace="ns")
    except PineconeApiException as error:
        assert error.status == 503
    else:
        raise AssertionError("the second delete should fail")
    assert index.describe_index_stats().namespaces["ns"].vector_count == 7
    index.delete_namespace(namespace="ns")
    assert index.describe_index_stats().namespaces == {}
    print("fakes: ok")
