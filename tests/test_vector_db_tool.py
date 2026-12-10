"""Tool `similarity_search` (grupo `vector_db`): vector store real, com índice e embeddings falsos."""
from typing import TypedDict

import pytest
from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.tools import tool as as_langchain_tool
from langchain_core.utils.function_calling import convert_to_openai_tool
from langgraph.graph import END, START, StateGraph

from src.agents.shared.tools import vector_db
from src.agents.shared.tools.vector_db import VectorDbTools
from src.harness.toolkit.build_toolkit import ToolkitBuilder
from src.harness.toolkit.side_channel import SideChannel
from src.harness.toolkit.turn_scope import KNOWLEDGE_BASES_KEY
from src.vector_store.pinecone.test.fakes import FakeIndex
from src.vector_store.pinecone.vector_store import VectorStore

CONFIG = {"vector_db": {"enabled": True, "tools": None}}
GROUPS = {"vector_db": VectorDbTools}


def make_store(index=None):
    return VectorStore(index or FakeIndex(), "knowledge_base_temp", DeterministicFakeEmbedding(size=8), 8)


def build(*files, index=None):
    store = make_store(index)
    for base_id, file_name, text in files:
        store.write_document(f"{base_id}.{file_name}", [Document(page_content=text)],
                             {"knowledge_base_id": base_id, "file_id": f"id-{file_name}", "file_name": file_name})
    channel = SideChannel()
    return VectorDbTools(channel, open_store=lambda namespace: store), channel


def search_inside_a_turn(tools, configurable, query="perfume", k=10):
    class State(TypedDict):
        answer: str

    graph = StateGraph(State)
    graph.add_node("search", lambda state: {"answer": tools.similarity_search(query, k=k)})
    graph.add_edge(START, "search")
    graph.add_edge("search", END)
    return graph.compile().invoke({"answer": ""}, config={"configurable": configurable})["answer"]


def search(tools, k=5, bases=("kb_a",)):
    return search_inside_a_turn(tools, {KNOWLEDGE_BASES_KEY: list(bases)}, k=k)


def test_toolkit_builder_offers_only_similarity_search():
    assert ToolkitBuilder(CONFIG, groups=GROUPS).tool_names() == {"similarity_search"}


def test_building_the_toolkit_does_not_connect_to_pinecone(monkeypatch):
    def explode(namespace):
        raise AssertionError("não deveria conectar antes do primeiro uso")

    monkeypatch.setattr(vector_db, "open_knowledge_store", explode)

    ToolkitBuilder(CONFIG, groups=GROUPS).build()


def test_schema_sent_to_the_model_makes_it_choose_k_between_3_and_10():
    tool = as_langchain_tool(ToolkitBuilder(CONFIG, groups=GROUPS).build()[0])

    function = convert_to_openai_tool(tool)["function"]

    assert function["name"] == "similarity_search"
    assert set(function["parameters"]["properties"]) == {"query", "k"}
    assert function["parameters"]["required"] == ["query", "k"]
    k = function["parameters"]["properties"]["k"]
    assert (k["type"], k["minimum"], k["maximum"]) == ("integer", 3, 10)
    assert "de 3 a 10" in function["description"]


def test_returns_source_score_and_the_text_as_it_was_saved():
    tools, _ = build(("kb_a", "catalogo.pdf", "# Perfumes\n\n| Item | Preço |\n|---|---|\n| Azul | 129 |"))

    answer = search(tools, k=3)

    assert answer.startswith("[1] catalogo.pdf (score ")
    assert answer.endswith("\n# Perfumes\n\n| Item | Preço |\n|---|---|\n| Azul | 129 |")


def test_publishes_the_documents_on_the_side_channel():
    tools, channel = build(("kb_a", "catalogo.pdf", "perfume"))

    search(tools)

    [publication] = channel.query(toolkit="vector_db", tool="similarity_search", kind="documents")
    [document] = publication.payload
    assert (document["file_id"], document["file_name"]) == ("id-catalogo.pdf", "catalogo.pdf")
    assert document["id"].startswith("kb_a.catalogo.pdf#") and isinstance(document["score"], float)


FILES = (("kb_a", "a.txt", "alfa"), ("kb_b", "b.txt", "beta"), ("kb_c", "c.txt", "gama"))


@pytest.mark.parametrize("configurable, expected", [
    ({KNOWLEDGE_BASES_KEY: ["kb_b"]}, {"b.txt"}),
    ({KNOWLEDGE_BASES_KEY: ["kb_a", "kb_c"]}, {"a.txt", "c.txt"}),
])
def test_the_search_stays_inside_the_bases_selected_in_the_turn(configurable, expected):
    tools, channel = build(*FILES)

    search_inside_a_turn(tools, configurable)

    [publication] = channel.query(kind="documents")
    assert {document["file_name"] for document in publication.payload} == expected


@pytest.mark.parametrize("configurable", [{}, {KNOWLEDGE_BASES_KEY: []}, {KNOWLEDGE_BASES_KEY: None}, None])
def test_without_a_selected_base_the_vector_store_is_never_touched(configurable):
    opened = []

    def open_store(namespace):
        opened.append(1)
        return make_store()

    channel = SideChannel()
    tools = VectorDbTools(channel, open_store=open_store)

    answer = (tools.similarity_search("perfume", k=5) if configurable is None
              else search_inside_a_turn(tools, configurable))

    assert opened == []
    assert answer.startswith("Busca não executada: nenhuma base de conhecimento marcada")
    assert channel.query(kind="documents") == []


@pytest.mark.parametrize("asked, sent", [(-3, 3), (1, 3), (3, 3), (7, 7), (10, 10), (500, 10)])
def test_k_out_of_range_is_adjusted_instead_of_failing_the_call(asked, sent):
    tools, channel = build(*[("kb_a", f"{n}.txt", f"texto {n}") for n in range(12)])

    search(tools, k=asked)

    [publication] = channel.query(kind="documents")
    assert len(publication.payload) == sent


def test_says_when_nothing_is_found():
    tools, _ = build()

    assert search(tools) == "Nenhum documento encontrado."


def test_search_failure_is_returned_to_the_model():
    index = FakeIndex()
    index.fail_on("query", 1, ConnectionError("sem rede"))
    tools, _ = build(index=index)

    answer = search(tools)

    assert answer.startswith("Erro na busca: ")


def test_connection_failure_is_returned_and_retried_on_the_next_call():
    attempts = []

    def failing_store(namespace):
        attempts.append(1)
        raise RuntimeError("chave ausente")

    tools = VectorDbTools(SideChannel(), open_store=failing_store)

    first = search(tools)
    search(tools)

    assert first == "Erro na busca: RuntimeError: chave ausente"
    assert len(attempts) == 2


def test_default_base_searches_its_own_namespace_without_filter_and_merges_with_the_user_ones():
    own, fixed = make_store(), VectorStore(FakeIndex(), "fixed", DeterministicFakeEmbedding(size=8), 8)
    own.write_document("kb_a.a", [Document(page_content="alfa")], {"knowledge_base_id": "kb_a", "file_name": "a.txt"})
    fixed.write_document("doc", [Document(page_content="beta")], {"file_name": "catalog.pdf"})
    stores = {"knowledge_base_temp": own, "fixed": fixed}
    channel = SideChannel()
    tools = VectorDbTools(channel, open_store=stores.__getitem__,
                          default_bases=({"id": "kb_default", "namespace": "fixed"},))

    search(tools, bases=("kb_a", "kb_default"))

    [publication] = channel.query(kind="documents")
    assert {document["file_name"] for document in publication.payload} == {"a.txt", "catalog.pdf"}
