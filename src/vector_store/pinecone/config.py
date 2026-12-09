"""Constantes do vector store no Pinecone: índice, namespace, modelo, lotes, limites do Pinecone e novas tentativas.

Os limites marcados com "assumido" vêm da documentação do Pinecone e não foram medidos; o runner (--write) confere
os que importam.
"""

INDEX_NAME = "backai-vectorstore"
NAMESPACE = "default"

INDEX_NAME_MAX_LENGTH = 45
NAMESPACE_MAX_LENGTH = 512
METRIC = "cosine"
CLOUD = "aws"
REGION = "us-east-1"
DELETION_PROTECTION = True
INDEX_READY_TIMEOUT_S = 300

EMBEDDING_MODEL = "text-embedding-3-large"
DIMENSIONS = 3072
EMBEDDING_BATCH_SIZE = 100

UPSERT_BATCH_SIZE = 32
LIST_PAGE_SIZE = 100
FETCH_BATCH_SIZE = 100
DELETE_BATCH_SIZE = 1000

K = 5
TOP_K_MAX = 10000

DOCUMENT_ID_MAX_LENGTH = 400
MAX_CHUNKS_PER_DOCUMENT = 99_999
METADATA_MAX_BYTES = 40960

TEXT_KEY = "text"
DOCUMENT_ID_KEY = "document_id"
CHUNK_INDEX_KEY = "chunk_index"
CREATED_AT_KEY = "created_at"
UPDATED_AT_KEY = "updated_at"
RESERVED_KEYS = frozenset({TEXT_KEY, DOCUMENT_ID_KEY, CHUNK_INDEX_KEY, CREATED_AT_KEY, UPDATED_AT_KEY})
DATE_SUFFIX = "_at"

RATE_LIMIT_RETRIES = 3
RATE_LIMIT_BACKOFF_S = 1.0
