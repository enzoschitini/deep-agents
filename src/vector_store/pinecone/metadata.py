"""Formato dos metadados no Pinecone: tipos aceitos, datas como segundos epoch UTC, filtros e limite de tamanho.

O Pinecone não tem tipo data. Toda chave terminada em "_at" guarda um datetime com fuso convertido para segundos
desde 1970 (UTC, inteiro) e volta como datetime UTC na leitura; assim os filtros de intervalo ($gte, $lt) funcionam.

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run python src/vector_store/pinecone/metadata.py

Confere: ida e volta de datas (inclusive de outro fuso), recusa de None, dict, datetime sem fuso, date, chave
reservada, número não finito e lista com não-texto; números inteiros que voltam como float viram int; filtro com
datetime aninhado em $and/$or; date_range; limite de 40 KB. As mensagens citam a chave, nunca o valor.
Esperado na última linha: "metadata: ok".
"""

import json
import math
import sys
from collections.abc import Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.vector_store.pinecone.config import (  # noqa: E402
    DATE_SUFFIX,
    METADATA_MAX_BYTES,
    RESERVED_KEYS,
)
from src.vector_store.pinecone.errors import InvalidInputError  # noqa: E402

type MetadataValue = str | int | float | bool | list[str]


class MetadataCodec:
    """Converte metadados entre o que o chamador usa (com datetime) e o que o Pinecone aceita (sem data nem null)."""

    def encode(self, metadata: Mapping[str, Any]) -> dict[str, MetadataValue]:
        """Valida e converte metadata do chamador; chaves reservadas do módulo são recusadas."""
        if not isinstance(metadata, Mapping):
            raise InvalidInputError(f"metadata must be a mapping, got {type(metadata).__name__}")
        encoded: dict[str, MetadataValue] = {}
        for key, value in metadata.items():
            if not isinstance(key, str) or not key.strip():
                raise InvalidInputError("metadata keys must be non-empty strings")
            if key in RESERVED_KEYS:
                raise InvalidInputError(f"metadata key {key!r} is reserved (written by the vector store)")
            encoded[key] = self._encode_value(key, value)
        return encoded

    def decode(self, metadata: Mapping[str, Any]) -> dict[str, Any]:
        """Converte metadata lido do Pinecone: float inteiro vira int e chave "_at" numérica vira datetime UTC."""
        decoded: dict[str, Any] = {}
        for key, value in metadata.items():
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            if key.endswith(DATE_SUFFIX) and isinstance(value, int) and not isinstance(value, bool):
                value = self.from_epoch(value)
            decoded[key] = value
        return decoded

    def encode_filter(self, filter: Mapping[str, Any]) -> dict[str, Any]:
        """Copia o filtro trocando todo datetime por segundos epoch; o resto o Pinecone valida."""
        if not isinstance(filter, Mapping):
            raise InvalidInputError(f"filter must be a mapping, got {type(filter).__name__}")
        return self._encode_filter_value(filter)

    def ensure_size(self, metadata: Mapping[str, Any]) -> None:
        """Recusa metadata acima de METADATA_MAX_BYTES em JSON UTF-8 (o limite do Pinecone por vetor)."""
        size = len(json.dumps(metadata, ensure_ascii=False).encode("utf-8"))
        if size > METADATA_MAX_BYTES:
            raise InvalidInputError(f"metadata has {size} bytes; the limit per vector is {METADATA_MAX_BYTES}")

    def to_epoch(self, value: datetime) -> int:
        """Segundos desde 1970 em UTC de um datetime com fuso; sem fuso, erro em vez de adivinhar."""
        if not isinstance(value, datetime):
            raise InvalidInputError(f"expected a datetime, got {type(value).__name__}")
        if value.tzinfo is None or value.utcoffset() is None:
            raise InvalidInputError("datetime without timezone; use datetime.now(UTC) or set tzinfo")
        return int(value.timestamp())

    @staticmethod
    def from_epoch(value: float) -> datetime:
        """datetime UTC a partir de segundos epoch."""
        return datetime.fromtimestamp(value, UTC)

    @staticmethod
    def date_range(field: str, start: datetime | None = None, end: datetime | None = None) -> dict[str, Any]:
        """Filtro {field: {"$gte": start, "$lt": end}} com os limites dados; combine com outros filtros via $and."""
        if not isinstance(field, str) or not field.endswith(DATE_SUFFIX):
            raise InvalidInputError(f"date field must end with {DATE_SUFFIX!r}, got {field!r}")
        if start is None and end is None:
            raise InvalidInputError("date_range needs start, end or both")
        bounds: dict[str, datetime] = {}
        if start is not None:
            bounds["$gte"] = start
        if end is not None:
            bounds["$lt"] = end
        for bound in bounds.values():
            if not isinstance(bound, datetime) or bound.tzinfo is None or bound.utcoffset() is None:
                raise InvalidInputError("date_range bounds must be datetimes with timezone")
        if start is not None and end is not None and start >= end:
            raise InvalidInputError("date_range start must be before end")
        return {field: bounds}

    def _encode_value(self, key: str, value: Any) -> MetadataValue:
        """Um valor de metadado no formato do Pinecone; a mensagem de erro cita só a chave."""
        is_date_key = key.endswith(DATE_SUFFIX)
        if isinstance(value, datetime):
            if not is_date_key:
                raise InvalidInputError(f"metadata key {key!r} holds a datetime; date keys must end with {DATE_SUFFIX!r}")
            if value.tzinfo is None or value.utcoffset() is None:
                raise InvalidInputError(f"metadata key {key!r}: datetime without timezone")
            return self.to_epoch(value)
        if is_date_key:
            raise InvalidInputError(f"metadata key {key!r} ends with {DATE_SUFFIX!r} and must hold a datetime with timezone")
        if isinstance(value, date):
            raise InvalidInputError(f"metadata key {key!r}: date is not accepted; use a datetime with timezone")
        if isinstance(value, bool | int | str):
            return value
        if isinstance(value, float):
            if not math.isfinite(value):
                raise InvalidInputError(f"metadata key {key!r}: number must be finite")
            return value
        if isinstance(value, list | tuple) and all(isinstance(item, str) for item in value):
            return list(value)
        kind = "list with non-string items" if isinstance(value, list | tuple) else type(value).__name__
        raise InvalidInputError(f"metadata key {key!r}: {kind} is not accepted (use str, number, bool or list[str])")

    def _encode_filter_value(self, value: Any) -> Any:
        """Percorre dicts e listas do filtro convertendo datetime; date sem hora e datetime sem fuso são recusados."""
        if isinstance(value, Mapping):
            return {key: self._encode_filter_value(item) for key, item in value.items()}
        if isinstance(value, list | tuple):
            return [self._encode_filter_value(item) for item in value]
        if isinstance(value, datetime):
            return self.to_epoch(value)
        if isinstance(value, date):
            raise InvalidInputError("filter has a date; use a datetime with timezone")
        return value


if __name__ == "__main__":
    from datetime import timedelta, timezone

    codec = MetadataCodec()
    brasilia = timezone(timedelta(hours=-3))
    published = datetime(2026, 12, 9, 10, 30, tzinfo=brasilia)

    encoded = codec.encode({"file_name": "manual.md", "published_at": published, "pages": 12, "score": 0.5,
                            "approved": True, "tags": ("faq", "pix")})
    assert encoded["published_at"] == int(published.timestamp()) and isinstance(encoded["published_at"], int)
    assert encoded["tags"] == ["faq", "pix"]
    from_pinecone = {**encoded, "pages": 12.0, "published_at": float(encoded["published_at"])}
    decoded = codec.decode(from_pinecone)
    assert decoded["published_at"] == published and decoded["published_at"].tzinfo == UTC
    assert decoded["pages"] == 12 and isinstance(decoded["pages"], int)
    assert decoded["score"] == 0.5 and decoded["approved"] is True
    assert codec.decode({"created_at": "2024-01-01T00:00:00"})["created_at"] == "2024-01-01T00:00:00"

    rejected = [
        {"owner": None}, {"extra": {"a": 1}}, {"seen_at": datetime(2026, 1, 1)}, {"day": date(2026, 1, 1)},
        {"text": "x"}, {"created_at": published}, {"ratio": float("nan")}, {"tags": ["a", 1]},
        {"seen_at": 1700000000}, {"when": published}, {"": "x"},
    ]
    for bad in rejected:
        try:
            codec.encode(bad)
        except InvalidInputError as error:
            assert "secret-value" not in str(error)
        else:
            raise AssertionError(f"{bad!r} should be rejected")
    try:
        codec.encode({"owner": None, "token": "secret-value"})
    except InvalidInputError as error:
        assert "owner" in str(error) and "secret-value" not in str(error)

    start = datetime(2026, 12, 1, tzinfo=UTC)
    end = datetime(2027, 1, 1, tzinfo=UTC)
    window = MetadataCodec.date_range("created_at", start=start, end=end)
    assert window == {"created_at": {"$gte": start, "$lt": end}}
    assert MetadataCodec.date_range("created_at", start=start) == {"created_at": {"$gte": start}}
    for args in (("created", start, None), ("created_at", None, None), ("created_at", end, start),
                 ("created_at", datetime(2026, 1, 1), None)):
        try:
            MetadataCodec.date_range(*args)
        except InvalidInputError:
            pass
        else:
            raise AssertionError(f"date_range{args!r} should be rejected")

    flt = codec.encode_filter({"$and": [{"status": {"$eq": "approved"}}, window, {"$or": [{"x_at": {"$lt": end}}]}]})
    assert flt["$and"][1]["created_at"] == {"$gte": int(start.timestamp()), "$lt": int(end.timestamp())}
    assert flt["$and"][2]["$or"][0]["x_at"]["$lt"] == int(end.timestamp())
    for bad_filter in ({"x_at": {"$gte": datetime(2026, 1, 1)}}, {"d": {"$eq": date(2026, 1, 1)}}):
        try:
            codec.encode_filter(bad_filter)
        except InvalidInputError:
            pass
        else:
            raise AssertionError(f"{bad_filter!r} should be rejected")

    codec.ensure_size({"text": "a" * 40_000})
    try:
        codec.ensure_size({"text": "ç" * 30_000})
    except InvalidInputError as error:
        assert "60" in str(error)
    else:
        raise AssertionError("metadata over 40 KB should be rejected")
    try:
        codec.to_epoch(datetime(2026, 1, 1))
    except InvalidInputError:
        pass
    else:
        raise AssertionError("naive datetime should be rejected")
    assert MetadataCodec.from_epoch(0) == datetime(1970, 1, 1, tzinfo=UTC)
    print("metadata: ok")
