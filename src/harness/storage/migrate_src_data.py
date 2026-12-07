"""Migração única de `src/data` para `local_database/`. Copia e converte; nunca apaga a origem.

Conferir sem gravar: `uv run python -m src.harness.storage.migrate_src_data --dry-run`.
Migrar: `uv run python -m src.harness.storage.migrate_src_data`.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import shutil
import sys
from pathlib import Path
from typing import Any

from src.harness.paths import LOCAL_DATABASE_DIR, PACKAGE_DIR
from src.harness.storage.base import StorageError
from src.harness.storage.factory import Storage, StorageSettings

SOURCE_DIR = PACKAGE_DIR / "data"
CSV_NAME = "local_database.csv"
FIELDS = ("id", "session_id", "role", "content", "created_at")

logger = logging.getLogger(__name__)


class LocalDatabaseMigration:
    """Leva mensagens, títulos, estrelas e anexos para as coleções e copia tracing, workspace e `agent_result.json`."""

    def __init__(self, source: Path, target: Path, storage: Storage) -> None:
        self._source = Path(source)
        self._target = Path(target)
        self._storage = storage

    def plan(self) -> dict[str, int]:
        """Quanto seria migrado, sem gravar nada."""
        try:
            return {"messages": len(self._csv_rows()), "sessions": len(self._session_values()),
                    "attachments": sum(len(files) for files in self._attachment_index().values()),
                    "runs": self._count_dirs(self._source / "tracing" / "runs"),
                    "workspace": self._count_files(self._source / "workspace")}
        except (OSError, ValueError) as error:
            logger.exception("falha ao ler %s", self._source)
            raise StorageError(f"falha ao ler {self._source}: {error}") from error

    def apply(self) -> dict[str, int]:
        """Migra tudo e devolve quanto foi gravado; recusa se `local_database` já tiver dados."""
        try:
            self._ensure_empty()
            return {"messages": self._messages(), "sessions": self._sessions(), "attachments": self._attachments(),
                    "files": self._copy_folders()}
        except (OSError, ValueError) as error:
            logger.exception("falha ao migrar %s", self._source)
            raise StorageError(f"falha ao migrar {self._source}: {error}") from error

    def _ensure_empty(self) -> None:
        """`StorageError` se `messages`, `sessions` ou `attachments` já têm documentos."""
        for name in ("messages", "sessions", "attachments"):
            if self._storage.database.collection(name).find({}):
                logger.error("local_database já tem dados na coleção %s", name)
                raise StorageError(f"local_database já tem dados (coleção {name}); nada foi migrado")

    def _messages(self) -> int:
        """Cada linha do CSV vira um documento de `messages`, com os mesmos ids e datas."""
        messages = self._storage.database.collection("messages")
        rows = self._csv_rows()
        for row in rows:
            messages.insert({field: row.get(field, "") for field in FIELDS})
        return len(rows)

    def _sessions(self) -> int:
        """Títulos e estrelas viram um documento `{id, title?, starred?}` por sessão."""
        sessions = self._storage.database.collection("sessions")
        values = self._session_values()
        for session_id, changes in values.items():
            sessions.upsert(session_id, changes)
        return len(values)

    def _attachments(self) -> int:
        """Cada anexo do índice vira um documento de `attachments` e a cópia vai para `files/attachments/`."""
        records = self._storage.database.collection("attachments")
        folder = self._source / "attachments"
        count = 0
        for message_id, files in self._attachment_index().items():
            for meta in files:
                suffix = Path(str(meta.get("name"))).suffix.lower()
                copy = folder / f"{meta.get('id')}{suffix}"
                if not copy.is_file():
                    logger.warning("cópia do anexo ausente, pulado: %s", copy)
                    continue
                self._storage.files.put(f"attachments/{meta['id']}{suffix}", copy)
                records.insert({**meta, "message_id": message_id})
                count += 1
        return count

    def _copy_folders(self) -> int:
        """Copia `tracing/`, `workspace/` e `agent_result.json`; devolve quantos arquivos foram copiados."""
        copied = 0
        for source, target in ((self._source / "tracing", self._storage.tracing_dir),
                               (self._source / "workspace", self._target / "workspace")):
            if source.is_dir():
                shutil.copytree(source, target, dirs_exist_ok=True)
                copied += self._count_files(source)
        result = self._source / "agent_result.json"
        if result.is_file():
            self._target.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(result, self._target / result.name)
            copied += 1
        return copied

    def _csv_rows(self) -> list[dict[str, str]]:
        path = self._source / CSV_NAME
        if not path.is_file() or path.stat().st_size == 0:
            return []
        with path.open(newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))

    def _session_values(self) -> dict[str, dict[str, Any]]:
        values: dict[str, dict[str, Any]] = {}
        titles = self._json(self._source / "session_titles.json", {})
        for session_id, title in (titles.items() if isinstance(titles, dict) else ()):
            values.setdefault(str(session_id), {})["title"] = str(title)
        stars = self._json(self._source / "session_stars.json", [])
        for session_id in (stars if isinstance(stars, list) else ()):
            values.setdefault(str(session_id), {})["starred"] = True
        return values

    def _attachment_index(self) -> dict[str, list[dict[str, Any]]]:
        index = self._json(self._source / "attachments" / "index.json", {})
        return index if isinstance(index, dict) else {}

    @staticmethod
    def _json(path: Path, default: Any) -> Any:
        if not path.is_file():
            return default
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def _count_dirs(path: Path) -> int:
        return sum(1 for item in path.iterdir() if item.is_dir()) if path.is_dir() else 0

    @staticmethod
    def _count_files(path: Path) -> int:
        return sum(1 for item in path.rglob("*") if item.is_file()) if path.is_dir() else 0


def main(argv: list[str] | None = None) -> int:
    """Linha de comando: `--dry-run` só conta; sem ele, migra."""
    parser = argparse.ArgumentParser(description="Migra src/data per local_database.")
    parser.add_argument("--dry-run", action="store_true", help="conta soltanto, senza scrivere")
    parser.add_argument("--source", type=Path, default=SOURCE_DIR, help=f"cartella di origine (default: {SOURCE_DIR})")
    parser.add_argument("--target", type=Path, default=LOCAL_DATABASE_DIR,
                        help=f"cartella di destinazione (default: {LOCAL_DATABASE_DIR})")
    args = parser.parse_args(argv)
    try:
        migration = LocalDatabaseMigration(args.source, args.target, Storage.open(StorageSettings(root=args.target)))
        counts = migration.plan() if args.dry_run else migration.apply()
    except StorageError as error:
        print(f"errore: {error}")
        return 1
    print(f"{'da migrare' if args.dry_run else 'migrato'}: {args.source} -> {args.target}")
    for name, count in counts.items():
        print(f"  {name}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
