"""Ajustes do Pinecone: nomes das variáveis de ambiente e valores padrão do índice, da busca e da manutenção."""

import os

API_KEY_ENV = "PINECONE_API_KEY"
INDEX_NAME_ENV = "PINECONE_INDEX_NAME"
NAMESPACE_ENV = "PINECONE_NAMESPACE"
REGION_ENV = "PINECONE_ENVIRONMENT"
EMBEDDING_MODEL_ENV = "OPENAI_EMBEDDING_MODEL"

INDEX_NAME = "backai-vectorstore"
NAMESPACE = "default"
TEXT_KEY = "text"

INDEX_NAME_MAX_LENGTH = 45
NAMESPACE_MAX_LENGTH = 512
METRIC = "cosine"
CLOUD = "aws"
REGION = "us-east-1"
DELETION_PROTECTION = "disabled"

EMBEDDING_MODEL = "text-embedding-3-large"
DIMENSIONS = 3072
EMBEDDING_BATCH_SIZE = 100

TOP_K = 10000
K = 5

DELETE_BATCH_SIZE = 1000
