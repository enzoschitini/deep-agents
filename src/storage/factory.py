"""O único ponto que decide para onde os dados vão. Banco novo: implementar as portas de `base.py` e somar um caso."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from src.storage.base import Database, FileStore, StorageError
from src.storage.local import LocalFileStore, LocalJsonDatabase

BACKENDS = ("local",)
LOCAL_DATABASE_DIR = Path(__file__).resolve().parents[2] / "local_database"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class StorageSettings:
    """Qual backend usar e onde ele guarda os dados."""

    backend: str = "local"
    root: Path = LOCAL_DATABASE_DIR


@dataclass(frozen=True)
class Storage:
    """Coleções, arquivos e a pasta do rastreamento de um backend já escolhido."""

    database: Database
    files: FileStore
    tracing_dir: Path

    @classmethod
    def open(cls, settings: StorageSettings) -> Storage:
        """Monta o backend de `settings` sem tocar no disco (as pastas nascem na primeira gravação)."""
        if settings.backend == "local":
            root = Path(settings.root)
            return cls(LocalJsonDatabase(root / "collections"), LocalFileStore(root / "files"), root / "tracing")
        logger.error("backend de armazenamento desconhecido: %s", settings.backend)
        raise StorageError(f"backend desconhecido: {settings.backend!r} (conhecidos: {', '.join(BACKENDS)})")
