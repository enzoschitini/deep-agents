"""Arquivos consultados: ranking por score, streamer, persistência e entrega à página."""
from types import SimpleNamespace

from src.harness.document_sources import DocumentSourceStore, rank_documents
from src.harness.streaming.streamer import _Run
from src.harness.toolkit.side_channel import SideChannel
from src.storage.factory import Storage, StorageSettings


def chunk(file_name, score, file_id=None):
    return {"id": f"{file_name}#{score}", "file_id": file_id or f"id-{file_name}", "file_name": file_name,
            "score": score}


def test_one_entry_per_file_with_its_best_score_highest_first():
    ranked = rank_documents([[chunk("b.pdf", 0.4), chunk("a.pdf", 0.9)], [chunk("b.pdf", 0.7), chunk("c.pdf", 0.1)]])

    assert [(d["file_name"], d["score"]) for d in ranked] == [("a.pdf", 0.9), ("b.pdf", 0.7), ("c.pdf", 0.1)]


def test_the_run_collects_only_the_documents_of_its_turn():
    channel = SideChannel()
    channel.begin_turn()
    channel.publish("vector_db", "similarity_search", "documents", [chunk("old.pdf", 0.9)])
    turn = channel.begin_turn()
    channel.publish("vector_db", "similarity_search", "documents", [chunk("new.pdf", 0.5)])

    run = SimpleNamespace(channel=channel, turn=turn)

    assert [d["file_name"] for d in _Run._collect_documents(run)] == ["new.pdf"]


def test_the_documents_stay_linked_to_the_answer_until_it_is_removed(tmp_path):
    store = DocumentSourceStore(Storage.open(StorageSettings(root=tmp_path)).database.collection("message_documents"))
    documents = rank_documents([[chunk("a.pdf", 0.9)]])

    store.link("m1", documents)
    store.link("m2", documents)
    store.prune({"m2"})

    assert store.for_records(["m1", "m2"]) == {"m2": documents}
