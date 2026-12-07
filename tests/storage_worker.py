"""Processo filho do teste de concorrência: insere documentos numa coleção local."""

from src.harness.storage.local import LocalJsonCollection


def insert_many(path: str, prefix: str, count: int) -> None:
    """Insere `count` documentos com ids `<prefix>-<n>` na coleção em `path`."""
    collection = LocalJsonCollection(path)
    for number in range(count):
        collection.insert({"id": f"{prefix}-{number}", "n": number})
