"""Contrato comum dos conversores."""

from typing import Protocol


class DocumentConverter(Protocol):
    """Converte os bytes de um arquivo em Markdown."""

    def convert(self, data: bytes) -> str:
        """Markdown de data; levanta ConversionError se o arquivo não puder ser lido."""
        ...
