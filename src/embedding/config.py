"""Ajustes da quebra em chunks do fluxo de embedding (tamanhos em caracteres)."""

CHUNK_SIZE = 2000
CHUNK_OVERLAP = 200
HEADING_SEPARATOR = " > "

NAMESPACE = "knowledge_base_temp"
COLLECTION = "knowledge_bases"
ACCEPTED_EXTENSIONS = ("txt", "pdf", "docx", "csv")
MAX_FILE_BYTES = 50 * 1024 * 1024
FILE_ID_LENGTH = 16
BASE_ID_LENGTH = 12
NAME_MAX_LENGTH = 80
DESCRIPTION_MAX_LENGTH = 300
