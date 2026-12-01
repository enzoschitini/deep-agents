"""Tool `similarity_search` (grupo `vector_db`): retriever real, com índice e embeddings falsos."""
from types import SimpleNamespace

import pytest
from langchain_core.tools import tool as as_langchain_tool
from langchain_core.utils.function_calling import convert_to_openai_tool

from deep_agents.agents.shared.tools.vector_db import pinecone_retriever
from deep_agents.agents.shared.tools.vector_db.pinecone_retriever import PineconeRetriever
from deep_agents.harness.toolkit.build_toolkit import ToolkitBuilder
from deep_agents.harness.toolkit.side_channel import SideChannel
from deep_agents.agents.shared.tools.vector_db.tool import VectorDbTools

CONFIG = {"vector_db": {"enabled": True, "tools": None}}
GROUPS = {"vector_db": VectorDbTools}

MATCH = {
    "id": "abc",
    "score": 0.4321,
    "metadata": {"text": r"QUASAR \nBLUE \nR$ 129,90", "file_name": "Catálogo.pdf", "file_id": "f1"},
}


class FakeIndex:
    def __init__(self, matches=(), error=None):
        self.matches, self.error, self.calls = list(matches), error, []

    def query(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(matches=self.matches)


def build(index):
    client = SimpleNamespace(
        index=index,
        embedding_model=SimpleNamespace(embed_query=lambda text: [0.1, 0.2]),
        main_namespace="ns",
    )
    channel = SideChannel()
    return VectorDbTools(channel, retriever=PineconeRetriever(client=client)), channel


def test_toolkit_builder_offers_only_similarity_search():
    assert ToolkitBuilder(CONFIG, groups=GROUPS).tool_names() == {"similarity_search"}


def test_building_the_toolkit_does_not_connect_to_pinecone(monkeypatch):
    def explode(*args, **kwargs):
        raise AssertionError("não deveria conectar antes do primeiro uso")

    monkeypatch.setattr(pinecone_retriever, "PineconeRetriever", explode)

    ToolkitBuilder(CONFIG, groups=GROUPS).build()


def test_schema_sent_to_the_model_makes_it_choose_k_between_3_and_10():
    # mesma conversão que o agente faz antes de entregar as tools ao modelo
    tool = as_langchain_tool(ToolkitBuilder(CONFIG, groups=GROUPS).build()[0])

    function = convert_to_openai_tool(tool)["function"]

    assert function["name"] == "similarity_search"
    assert set(function["parameters"]["properties"]) == {"query", "k"}
    assert function["parameters"]["required"] == ["query", "k"]
    k = function["parameters"]["properties"]["k"]
    assert (k["type"], k["minimum"], k["maximum"]) == ("integer", 3, 10)
    assert "de 3 a 10" in function["description"]


def test_returns_source_score_and_clean_text_to_the_model():
    index = FakeIndex([MATCH])
    tools, _ = build(index)

    answer = tools.similarity_search("perfume masculino", k=3)

    assert answer == "[1] Catálogo.pdf (score 0.432)\nQUASAR BLUE R$ 129,90"
    assert index.calls[0]["top_k"] == 3
    assert index.calls[0]["namespace"] == "ns"


def test_publishes_the_documents_on_the_side_channel():
    tools, channel = build(FakeIndex([MATCH]))

    tools.similarity_search("perfume", k=5)

    [publication] = channel.query(toolkit="vector_db", tool="similarity_search", kind="documents")
    assert publication.payload == [
        {"id": "abc", "file_id": "f1", "file_name": "Catálogo.pdf", "score": 0.4321}
    ]


@pytest.mark.parametrize("asked, sent", [(-3, 3), (1, 3), (3, 3), (7, 7), (10, 10), (500, 10)])
def test_k_out_of_range_is_adjusted_instead_of_failing_the_call(asked, sent):
    index = FakeIndex()
    tools, _ = build(index)

    as_langchain_tool(tools.similarity_search).invoke({"query": "perfume", "k": asked})

    assert index.calls[0]["top_k"] == sent


def test_says_when_nothing_is_found():
    tools, _ = build(FakeIndex())

    assert tools.similarity_search("perfume", k=5) == "Nenhum documento encontrado."


def test_search_failure_is_returned_to_the_model():
    tools, _ = build(FakeIndex(error=ConnectionError("sem rede")))

    answer = tools.similarity_search("perfume", k=5)

    assert answer.startswith("Erro na busca: RuntimeError:")
    assert "sem rede" in answer


def test_connection_failure_is_returned_and_retried_on_the_next_call(monkeypatch):
    attempts = []

    def failing_retriever():
        attempts.append(1)
        raise RuntimeError("chave ausente")

    monkeypatch.setattr(pinecone_retriever, "PineconeRetriever", failing_retriever)
    tools = VectorDbTools(SideChannel())

    first = tools.similarity_search("perfume", k=5)
    tools.similarity_search("perfume", k=5)

    assert first == "Erro na busca: RuntimeError: chave ausente"
    assert len(attempts) == 2
