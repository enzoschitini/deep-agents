"""Armazenamento local e quem o usa: coleções, arquivos, memória, anexos, migração e a regra de dependência.

Teste (sem custo): `uv run --with pytest python -m pytest tests/test_storage.py`.
"""

import ast
import csv
import io
import json
import multiprocessing
import os
import time
import zipfile
from pathlib import Path

import pytest

from src.harness import paths
from src.harness.attachments.docx import docx_to_html
from src.harness.attachments.store import AttachmentStore
from src.harness.memory.build_memory import MemoryBuilder
from src.harness.memory.storage.collection_messages import CollectionMemoryRepository
from src.harness.memory.storage.storage_memory import StorageMemory
from src.harness.spec import MemorySettings
from src.storage.base import AnyOf, StorageError
from src.storage.factory import Storage, StorageSettings
from src.storage.local import LocalFileStore, LocalJsonCollection, LocalJsonDatabase
from src.storage.migrate_src_data import LocalDatabaseMigration, main
from tests.storage_worker import insert_many


@pytest.fixture
def storage(tmp_path):
    return Storage.open(StorageSettings(root=tmp_path / "db"))


# ------------------------------------------------------------------ coleções
def test_collection_crud_keeps_insertion_order(tmp_path):
    people = LocalJsonDatabase(tmp_path).collection("people")

    people.insert({"id": "b", "team": "x"})
    people.insert({"id": "a", "team": "y"})
    people.insert({"id": "c", "team": "x"})
    people.upsert("a", {"team": "x", "age": 3})
    people.upsert("d", {"team": "z"})

    assert [p["id"] for p in people.find({"team": "x"})] == ["b", "a", "c"]
    assert people.get("a") == {"id": "a", "team": "x", "age": 3}
    assert people.get("d") == {"id": "d", "team": "z"}
    assert people.get("nada") is None
    assert people.delete({"team": "x"}) == 3
    assert [p["id"] for p in people.find({})] == ["d"]


def test_envelope_on_disk(tmp_path):
    LocalJsonDatabase(tmp_path).collection("notes").insert({"id": "1", "text": "olá"})

    data = json.loads((tmp_path / "notes.json").read_text(encoding="utf-8"))

    assert data["collection"] == "notes" and data["schema_version"] == 1 and data["updated_at"]
    assert data["documents"] == [{"id": "1", "text": "olá"}]


def test_any_of_and_missing_fields(tmp_path):
    items = LocalJsonDatabase(tmp_path).collection("items")
    for ident in "abcd":
        items.insert({"id": ident})
    items.upsert("a", {"tag": None})

    assert [i["id"] for i in items.find({"id": AnyOf(["a", "c", "z"])})] == ["a", "c"]
    assert [i["id"] for i in items.find({"tag": None})] == ["a"]
    assert items.find({"id": AnyOf([])}) == []


def test_delete_without_match_does_not_rewrite(tmp_path):
    items = LocalJsonDatabase(tmp_path).collection("items")
    items.insert({"id": "a"})
    before = (tmp_path / "items.json").stat().st_mtime_ns

    assert items.delete({"id": "zzz"}) == 0
    assert (tmp_path / "items.json").stat().st_mtime_ns == before


@pytest.mark.parametrize("document", [{"id": "a"}, {"name": "sem id"}, {"id": ""}])
def test_insert_refuses_repeated_or_missing_id(tmp_path, document):
    items = LocalJsonDatabase(tmp_path).collection("items")
    items.insert({"id": "a"})

    with pytest.raises(StorageError):
        items.insert(document)


@pytest.mark.parametrize("name", ["", "../x", "Mai", "a b", "a/b"])
def test_collection_name_is_validated(tmp_path, name):
    with pytest.raises(StorageError):
        LocalJsonDatabase(tmp_path).collection(name)


def test_same_name_gives_the_same_collection(tmp_path):
    database = LocalJsonDatabase(tmp_path)

    assert database.collection("x") is database.collection("x")


def test_corrupt_file_fails_and_stays_intact(tmp_path):
    path = tmp_path / "items.json"
    path.write_text("{ quebrado", encoding="utf-8")
    items = LocalJsonDatabase(tmp_path).collection("items")

    with pytest.raises(StorageError, match="corrompida"):
        items.find({})
    with pytest.raises(StorageError):
        items.insert({"id": "a"})
    assert path.read_text(encoding="utf-8") == "{ quebrado"


def test_stale_lock_is_removed(tmp_path):
    lock = tmp_path / ".items.lock"
    lock.write_text("", encoding="utf-8")
    old = time.time() - LocalJsonCollection.STALE_AFTER - 5
    os.utime(lock, (old, old))

    LocalJsonCollection(tmp_path / "items.json").insert({"id": "a"})

    assert not lock.exists()


def test_busy_lock_times_out(tmp_path, monkeypatch):
    (tmp_path / ".items.lock").write_text("", encoding="utf-8")
    items = LocalJsonCollection(tmp_path / "items.json")
    monkeypatch.setattr(items, "LOCK_TIMEOUT", 0.2)

    with pytest.raises(StorageError, match="ocupada"):
        items.insert({"id": "a"})


def test_two_processes_insert_without_losing_documents(tmp_path):
    path = str(tmp_path / "items.json")
    context = multiprocessing.get_context("spawn")
    workers = [context.Process(target=insert_many, args=(path, prefix, 200)) for prefix in ("p1", "p2")]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(120)

    assert [worker.exitcode for worker in workers] == [0, 0]
    assert len(LocalJsonCollection(path).find({})) == 400


# ------------------------------------------------------------------ arquivos
def test_file_store_roundtrip(tmp_path):
    source = tmp_path / "a.html"
    source.write_bytes(b"<p>oi</p>")
    files = LocalFileStore(tmp_path / "files")

    assert files.put("attachments/1.html", source) == 9
    assert files.read("attachments/1.html") == b"<p>oi</p>"
    assert files.read("attachments/2.html") is None
    assert files.keys("attachments/") == ["attachments/1.html"]
    assert files.delete("attachments/1.html") and not files.delete("attachments/1.html")
    assert files.keys("") == []


@pytest.mark.parametrize("key", ["", "../fora.txt", "a/../../fora.txt", "C:/x.txt", "a\\b.txt", ".env", "a/.git/x",
                                 "/abs.txt"])
def test_file_store_refuses_hostile_keys(tmp_path, key):
    with pytest.raises(StorageError):
        LocalFileStore(tmp_path / "files").read(key)


def test_storage_open_rejects_unknown_backend(tmp_path):
    with pytest.raises(StorageError, match="local"):
        Storage.open(StorageSettings(backend="mongo", root=tmp_path))


def test_storage_open_does_not_touch_disk(tmp_path):
    Storage.open(StorageSettings(root=tmp_path / "db"))

    assert not (tmp_path / "db").exists()


# ------------------------------------------------------------------ memória
def test_collection_memory_repository(storage):
    repo = CollectionMemoryRepository(storage.database.collection("messages"))
    first = repo.save("s1", "human", "  previsão do tempo em Roma  ")
    repo.save("s1", "ai", "Sol em Roma")
    repo.save("s2", "human", "receita de bolo")

    assert first.content == "previsão do tempo em Roma" and len(first.id) == 8
    assert repo.get(first.id) == first
    assert [r.role for r in repo.list("s1")] == ["human", "ai"]
    assert [r.content for r in repo.search("Roma tempo", 1)] == ["previsão do tempo em Roma"]
    assert repo.delete_messages([first.id]) == 1
    assert repo.delete_session("s1") == 1
    assert repo.delete_all() == 1 and repo.list() == []


def test_storage_memory_titles_and_stars_live_in_sessions(storage):
    sessions = storage.database.collection("sessions")
    memory = StorageMemory(CollectionMemoryRepository(storage.database.collection("messages")), sessions)
    memory.save_message("s1", "human", "oi")
    memory.save_message("s2", "human", "tchau")

    memory.rename_session("s1", "  Minha   conversa ")
    memory.star_session("s1", True)
    info = {s.id: s for s in memory.sessions()}

    assert (info["s1"].title, info["s1"].starred) == ("Minha conversa", True)
    assert (info["s2"].title, info["s2"].starred) == ("", False)
    assert sessions.get("s1") == {"id": "s1", "title": "Minha conversa", "starred": True}

    memory.delete_session("s1")
    assert sessions.find({}) == []
    memory.star_session("s2", True)
    memory.delete_all()
    assert sessions.find({}) == [] and memory.sessions() == []


def test_memory_builder_writes_messages_collection(storage, tmp_path):
    builder = MemoryBuilder(MemorySettings(), storage.database)
    builder.record_turn("oi", "olá")

    again = MemoryBuilder(MemorySettings(), storage.database, session_id=builder.session_id)

    assert (tmp_path / "db" / "collections" / "messages.json").is_file()
    assert again.history() == [{"role": "user", "content": "oi"}, {"role": "assistant", "content": "olá"}]


def test_storage_memory_folders_live_in_sessions(storage):
    memory = StorageMemory(CollectionMemoryRepository(storage.database.collection("messages")),
                           storage.database.collection("sessions"))
    for session_id in ("s1", "s2"):
        memory.save_message(session_id, "human", "oi")
    memory.set_folder(["s1", "s2"], "  Meu   projeto ")
    assert [s.folder for s in memory.sessions()] == ["Meu projeto", "Meu projeto"]
    memory.set_folder(["s2"], "")
    assert {s.id: s.folder for s in memory.sessions()} == {"s1": "Meu projeto", "s2": ""}


def test_fake_vectorial_keeps_stars_in_storage(storage):
    builder = MemoryBuilder(MemorySettings(database="fake_vectorial"), storage.database)
    builder.record_turn("oi", "olá")
    builder.star_session(builder.session_id, True)

    assert storage.database.collection("sessions").get(builder.session_id)["starred"] is True


def test_memory_builder_rejects_unknown_database(storage):
    with pytest.raises(ValueError):
        MemoryBuilder(MemorySettings(database="local_csv"), storage.database)


# ------------------------------------------------------------------ anexos
def _attachments(storage, tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "relatorio.html").write_text("<h1>oi</h1>", encoding="utf-8")
    return AttachmentStore(storage.database.collection("attachments"), storage.files, workspace)


def test_attachment_capture_link_get_and_prune(storage, tmp_path):
    store = _attachments(storage, tmp_path)

    meta = store.capture("/workspace/relatorio.html")
    store.link("msg1", [meta])

    assert set(meta) == {"id", "name", "kind", "size", "path"} and meta["kind"] == "html"
    assert store.for_records(["msg1", "msg2"]) == {"msg1": [meta]}
    assert store.get(meta["id"]) == (meta, b"<h1>oi</h1>")
    assert store.get("0" * 32) is None and store.get("../x") is None

    store.prune({"outra"})

    assert store.for_records(["msg1"]) == {}
    assert storage.files.keys("attachments/") == []


def test_attachment_capture_refuses_paths_outside_workspace(storage, tmp_path):
    store = _attachments(storage, tmp_path)

    assert store.capture("/etc/passwd") is None
    assert store.capture("/workspace/../segredo.html") is None


def test_attachment_with_missing_copy_is_not_found(storage, tmp_path):
    store = _attachments(storage, tmp_path)
    meta = store.capture("/workspace/relatorio.html")
    store.link("msg1", [meta])
    storage.files.delete(f"attachments/{meta['id']}.html")

    assert store.get(meta["id"]) is None


def test_docx_to_html_reads_bytes():
    body = ('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
            '<w:p><w:r><w:t>Olá &amp; tchau</w:t></w:r></w:p></w:body></w:document>')
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", body)

    assert docx_to_html(buffer.getvalue()) == "<p>Olá &amp; tchau</p>"
    with pytest.raises(ValueError):
        docx_to_html(b"nao e zip")


# ------------------------------------------------------------------ migração
def _old_data(root: Path) -> Path:
    source = root / "src_data"
    (source / "attachments").mkdir(parents=True)
    with (source / "local_database.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["id", "session_id", "role", "content", "created_at"])
        writer.writeheader()
        writer.writerow({"id": "m1", "session_id": "s1", "role": "human", "content": "oi, tudo?",
                         "created_at": "2026-12-01T10:00:00+00:00"})
        writer.writerow({"id": "m2", "session_id": "s1", "role": "ai", "content": "tudo, e você?",
                         "created_at": "2026-12-01T10:00:05+00:00"})
    (source / "session_titles.json").write_text(json.dumps({"s1": "Saudação"}), encoding="utf-8")
    (source / "session_stars.json").write_text(json.dumps(["s1"]), encoding="utf-8")
    file_id = "a" * 32
    meta = {"id": file_id, "name": "x.html", "kind": "html", "size": 3, "path": "/workspace/x.html"}
    lost = {**meta, "id": "b" * 32}
    (source / "attachments" / "index.json").write_text(json.dumps({"m2": [meta, lost]}), encoding="utf-8")
    (source / "attachments" / f"{file_id}.html").write_text("<p>", encoding="utf-8")
    (source / "tracing" / "runs" / "r1").mkdir(parents=True)
    (source / "tracing" / "runs" / "r1" / "run.json").write_text("{}", encoding="utf-8")
    (source / "workspace").mkdir()
    (source / "workspace" / "x.html").write_text("<p>", encoding="utf-8")
    (source / "agent_result.json").write_text("{}", encoding="utf-8")
    return source


def test_migration_plan_counts_without_writing(tmp_path):
    source, target = _old_data(tmp_path), tmp_path / "db"
    migration = LocalDatabaseMigration(source, target, Storage.open(StorageSettings(root=target)))

    assert migration.plan() == {"messages": 2, "sessions": 1, "attachments": 2, "runs": 1, "workspace": 1}
    assert not target.exists()


def test_migration_moves_everything_and_keeps_the_source(tmp_path):
    source, target = _old_data(tmp_path), tmp_path / "db"
    before = sorted(p.relative_to(source).as_posix() for p in source.rglob("*"))
    storage = Storage.open(StorageSettings(root=target))

    counts = LocalDatabaseMigration(source, target, storage).apply()

    assert counts == {"messages": 2, "sessions": 1, "attachments": 1, "files": 3}
    memory = MemoryBuilder(MemorySettings(), storage.database, session_id="s1")
    assert [(s.id, s.title, s.starred, s.count) for s in memory.sessions()] == [("s1", "Saudação", True, 2)]
    store = AttachmentStore(storage.database.collection("attachments"), storage.files, target / "workspace")
    assert store.get("a" * 32)[1] == b"<p>"
    assert (target / "tracing" / "runs" / "r1" / "run.json").is_file()
    assert (target / "workspace" / "x.html").is_file() and (target / "agent_result.json").is_file()
    assert sorted(p.relative_to(source).as_posix() for p in source.rglob("*")) == before


def test_migration_refuses_to_run_twice(tmp_path):
    source, target = _old_data(tmp_path), tmp_path / "db"
    storage = Storage.open(StorageSettings(root=target))
    LocalDatabaseMigration(source, target, storage).apply()

    with pytest.raises(StorageError, match="já tem dados"):
        LocalDatabaseMigration(source, target, storage).apply()


def test_migration_with_missing_source_counts_zero(tmp_path):
    migration = LocalDatabaseMigration(tmp_path / "nada", tmp_path / "db", Storage.open(StorageSettings(root=tmp_path)))

    assert set(migration.plan().values()) == {0}


def test_migration_cli(tmp_path, capsys):
    source, target = _old_data(tmp_path), tmp_path / "db"

    assert main(["--dry-run", "--source", str(source), "--target", str(target)]) == 0
    assert main(["--source", str(source), "--target", str(target)]) == 0
    assert main(["--source", str(source), "--target", str(target)]) == 1
    assert "messages: 2" in capsys.readouterr().out


# ------------------------------------------------------------------ dependência
def test_storage_imports_nothing_from_the_platform():
    found = []
    for path in (paths.PACKAGE_DIR / "storage").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [node.module or ""] if isinstance(node, ast.ImportFrom) else (
                [alias.name for alias in node.names] if isinstance(node, ast.Import) else [])
            found += [f"{path.name} importa {name}" for name in names
                      if name.startswith("src.") and not name.startswith("src.storage")]

    assert found == []


def test_domain_only_imports_the_storage_ports():
    found = []
    for folder in ("memory", "attachments"):
        for path in (paths.PACKAGE_DIR / "harness" / folder).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [node.module or ""] if isinstance(node, ast.ImportFrom) else (
                    [alias.name for alias in node.names] if isinstance(node, ast.Import) else [])
                found += [f"{path.name} importa {name}" for name in names if name.startswith("src.storage.local")]

    assert found == []
