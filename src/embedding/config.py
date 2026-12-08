"""Ajustes da quebra em chunks do fluxo de embedding (tamanhos em caracteres)."""

CHUNK_SIZE = 250
CHUNK_OVERLAP = 40
HEADERS_TO_SPLIT_ON = (("#", "h1"), ("##", "h2"), ("###", "h3"))
STRIP_HEADERS = True
HEADING_SEPARATOR = " > "
