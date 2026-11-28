import logging
import re
import sys
import textwrap

from pathlib import Path
from typing import List, Optional, Dict, Any, Union

_ROOT = Path(__file__).resolve().parents[4]  # raiz do repo (permite rodar com o botão Play)
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from deep_agents.memory.storage.vector_store.pinecone_client import PineconeClient  # noqa: E402
from deep_agents.memory.storage.vector_store.config import PineconeVectorStoreConfig  # noqa: E402

logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

_ESCAPE_PATTERN = re.compile(r'\\(u[0-9a-fA-F]{4}|[nrt"\\/])')


def decode_escapes(text: str) -> str:
    """
    Converts literal escape sequences stored in the index (e.g. "\\n", "\\u00c2") into real characters.
    Text without escape sequences is returned unchanged, including accented characters.
    """
    def replace(match: re.Match) -> str:
        code = match.group(1)
        if code.startswith("u"):
            return chr(int(code[1:], 16))
        return {"n": "\n", "r": "\r", "t": "\t"}.get(code, code)

    decoded = _ESCAPE_PATTERN.sub(replace, text)
    # Junta pares substitutos (emojis chegam como dois "\uXXXX")
    return decoded.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def print_documents(documents: List[Dict[str, Any]], width: int = 100) -> None:
    """
    Prints retrieved documents in a readable way: one block per document, with wrapped text.
    """
    if not documents:
        print("No documents found.")
        return

    for position, document in enumerate(documents, start=1):
        metadata = document.get("metadata", {})
        text = document.get("text") or metadata.get("text", "")

        print(f"\n[{position}] score={document.get('score')}  {metadata.get('file_name', '')}")
        print(f"    id: {document.get('id')}")
        # Os PDFs quebram o texto quase palavra a palavra: reagrupa tudo antes de quebrar na largura
        print(textwrap.fill(
            " ".join(text.split()),
            width=width,
            initial_indent="    ",
            subsequent_indent="    ",
        ))


class PineconeRetriever:
    """
    PineconeRetriever is a specialized class designed to interact with the Pinecone vector 
    search service, allowing efficient retrieval of documents based on vector similarity and metadata filtering.
    It manages the embedding model, index connection, and supports advanced querying features such as filters and pagination.
    
    Args:
    :param client (Optional[PineconeClient]): A PineconeClient instance to handle indexing and embedding operations. Default is None, which creates a new PineconeClient internally.

    Methods:
            similarity_search(): Performs a similarity search over the Pinecone index using a text query, returning the most relevant documents.
            get_all_docs_by_metadata(): Retrieves documents matching specified metadata filters, up to the batch size.
    """
    def __init__(self, client: Optional[PineconeClient] = None):
        logger.info("Initializing retriever")

        try:
            if not client:
                logger.debug("No client provided, creating default client")
                client = PineconeClient()

            self.config = PineconeVectorStoreConfig()
            self.batch_size = self.config.embedding_batch_size
            self.dimension = self.config.dimensions

            self.index = client.index
            self.embeddings = client.embedding_model
            self.namespace = client.main_namespace

            logger.debug(
                "Retriever initialized: batch_size=%s, dimension=%s, namespace=%s",
                self.batch_size,
                self.dimension,
                self.namespace,
            )

        except Exception as e:
            raise RuntimeError(f"Failed to initialize retriever - {str(e)}")

    def similarity_search(
        self,
        query: str,
        k: int = 5,
        filter_search: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Performs a similarity search for documents matching the given query string by embedding the query 
        and querying the Pinecone index with optional metadata filtering. Returns the top-k most relevant documents.

        Args:
        query (str): The text query string for which similarity search is to be performed.
        k (int): The number of top results to retrieve. Default is 5.
        filter_search (Optional[Dict[str, Any]]): Optional dictionary defining metadata filters to narrow the search.

        Returns:
                List[Dict[str, Any]]: A list of documents represented as dictionaries containing ID, text, metadata, and score.

        Raises:
                ValueError: If the query is empty or k is not greater than zero.
                RuntimeError: If there is a failure generating embeddings or querying Pinecone.
                ValueError: If the filter provided is invalid.
        """
        if not query:
            raise ValueError("The search query cannot be empty.")

        if k <= 0:
            raise ValueError("The parameter k must be greater than zero.")

        try:
            logger.debug("Generating embedding: query_preview=%s", query[:50])

            query_vector = self.embeddings.embed_query(query)

        except Exception as e:
            raise RuntimeError(f"Failed to generate embedding - {str(e)}")

        filter_query: Optional[Dict[str, Any]] = None

        try:
            if filter_search:
                key, value = list(filter_search.items())[0]

                if isinstance(value, list):
                    filter_query = {key: {"$in": value}}
                else:
                    filter_query = {key: {"$eq": value}}

                logger.debug("Filter applied: filter=%s", filter_query)

        except Exception as e:
            raise ValueError(f"Invalid filter - {str(e)}")

        try:
            logger.debug("Querying Pinecone: k=%s, namespace=%s", k, self.namespace)

            results = self.index.query(
                vector=query_vector,
                top_k=k,
                namespace=self.namespace,
                include_metadata=True,
                filter=filter_query,
            )

        except Exception as e:
            raise RuntimeError(f"Failure to query Pinecone - {str(e)}")

        documents: List[Dict[str, Any]] = []

        try:
            for match in getattr(results, "matches", []):
                metadata = match.get("metadata", {}).copy()

                document = {
                    "id": match.get("id"),
                    "text": decode_escapes(metadata.get("text", "")),
                    "metadata": metadata,
                    "score": match.get("score"),
                }

                document["metadata"].pop("text", None)
                documents.append(document)

            logger.debug("Results processed: results_count=%s", len(documents))

        except Exception as e:
            raise RuntimeError(f"Failed to process search results - {str(e)}")

        return documents

    def get_all_docs_by_metadata(
        self,
        batch_size: int | None = None,
        dimension: int | None = None,
        target_key: str = "file_id",
        target_value: Union[str, List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieves documents from the Pinecone index matching specific metadata values with a single
        query, allowing filtering by a specified key. Returns at most `batch_size` documents.

        Args:
        batch_size (int | None): Maximum number of documents to retrieve, capped at the configured batch size (the default).
        dimension (int | None): The embedding dimension to use for the dummy vector in the query. Defaults to configured dimension.
        target_key (str): The metadata key to filter documents by. Default is "file_id".
        target_value (Union[str, List[str]]): The value(s) of the metadata key to match documents against. Cannot be empty.

        Returns:
                List[Dict[str, Any]]: A list of documents represented as dictionaries containing ID, metadata, and score.

        Raises:
                ValueError: If target_value is empty.
                RuntimeError: If there is a failure retrieving data from Pinecone.
        """
        if not target_value:
            raise ValueError("target_value cannot be empty.")

        batch_size = (
            min(batch_size, self.batch_size)
            if batch_size and batch_size > 0
            else self.batch_size
        )

        dimension = (
            dimension if dimension and dimension > 0 else self.dimension
        )

        dummy_vector = [0.0] * dimension

        if isinstance(target_value, list):
            filter_query = {target_key: {"$in": target_value}}
        else:
            filter_query = {target_key: {"$eq": target_value}}

        logger.debug(
            "Starting retrieval: target_key=%s, batch_size=%s, namespace=%s",
            target_key,
            batch_size,
            self.namespace,
        )

        results: List[Dict[str, Any]] = []

        try:
            response = self.index.query(
                vector=dummy_vector,
                namespace=self.namespace,
                top_k=batch_size,
                include_metadata=True,
                include_values=False,
                filter=filter_query,
            )

            for match in response.get("matches", []):
                metadata = dict(match.get("metadata", {}))
                if "text" in metadata:
                    metadata["text"] = decode_escapes(metadata["text"])

                results.append(
                    {
                        "id": match["id"],
                        "metadata": metadata,
                        "score": match.get("score"),
                    }
                )

            if len(results) == batch_size:
                logger.warning(
                    "Result limit reached (%s): there may be more matching documents",
                    batch_size,
                )

            logger.debug("Retrieval completed: total_results=%s", len(results))

        except Exception as e:
            raise RuntimeError(f"Failed to retrieve vectors by target - {str(e)}")

        return results

if __name__ == "__main__":
    # Example usage of PineconeRetriever
    logging.basicConfig(level=logging.INFO)
    sys.stdout.reconfigure(errors="replace")  # símbolo que o terminal não suporta vira "?"
    try:
        retriever = PineconeRetriever()
        query_results = retriever.similarity_search("example query", k=3)
        print("Similarity Search Results:")
        print_documents(query_results)

        """
        metadata_results = retriever.get_all_docs_by_metadata(
            target_key="file_id",
            target_value="example_file_id"
        )
        print("Metadata Retrieval Results:", metadata_results)
        """

    except Exception as e:
        print(f"Error using PineconeRetriever: {e}")

    # uv run python -m deep_agents.memory.storage.vector_store.pinecone_retriever