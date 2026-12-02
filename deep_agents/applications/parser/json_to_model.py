"""JSON de exemplo ou de especificação entra; uma classe Pydantic sai.

Como testar, na raiz do repositório (sem API):
    uv run python deep_agents/applications/parser/json_to_model.py
    uv run python deep_agents/applications/parser/test/json_to_model_cases.py

Confere: exemplo aninhado, lista de objetos, especificação com restrições e erros de entrada.
Esperado na última linha: "json_to_model: ok". As mensagens de erro antes dela são provocadas pelo teste.
"""

import json
import keyword
import logging
import re
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum
from typing import Annotated, Any, Literal, Union
from uuid import UUID

from pydantic import AnyUrl, BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter, ValidationError, create_model

from deep_agents.applications.parser.errors import LOGGER_NAME, ConfigurationError, InvalidInputError, guarded

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

logger = logging.getLogger(f"{LOGGER_NAME}.JsonModelBuilder")

_EMAIL = Annotated[str, StringConstraints(pattern=EMAIL_PATTERN)]
_MODES = ("auto", "example", "spec")
_ENVELOPE = ("$name", "$description", "$config", "$fields")
_ROOT = "<raiz>"
_CLASS_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_TOKENS = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\S")
_SCALAR_VALUES = (str, int, float, type(None), datetime, date, time, Decimal, UUID)
_SAMPLE_KINDS = (
    (bool, "bool"),
    (int, "int"),
    (float, "float"),
    (str, "str"),
    (datetime, "datetime"),
    (date, "date"),
    (time, "time"),
    (Decimal, "decimal"),
    (UUID, "uuid"),
)
_SAMPLE_TYPES = {
    "str": str,
    "bool": bool,
    "int": int,
    "float": float,
    "decimal": Decimal,
    "date": date,
    "datetime": datetime,
    "time": time,
    "uuid": UUID,
}
_SCALARS = {
    "str": (str, "str"),
    "string": (str, "str"),
    "int": (int, "int"),
    "integer": (int, "int"),
    "float": (float, "float"),
    "number": (float, "float"),
    "bool": (bool, "bool"),
    "boolean": (bool, "bool"),
    "decimal": (Decimal, "decimal"),
    "date": (date, "date"),
    "datetime": (datetime, "datetime"),
    "time": (time, "time"),
    "timedelta": (timedelta, "timedelta"),
    "uuid": (UUID, "uuid"),
    "url": (AnyUrl, "url"),
    "email": (_EMAIL, "email"),
    "any": (Any, "any"),
}
_NUMERIC = frozenset({"ge", "le", "gt", "lt", "multiple_of"})
_LENGTH = frozenset({"min_length", "max_length"})
_CONSTRAINTS = ("ge", "le", "gt", "lt", "multiple_of", "max_digits", "decimal_places", "min_length", "max_length", "pattern")
_BASE_KEYS = {
    "int": _NUMERIC,
    "float": _NUMERIC,
    "decimal": _NUMERIC | {"max_digits", "decimal_places"},
    "str": _LENGTH | {"pattern"},
    "email": _LENGTH,
    "list": _LENGTH,
    "dict": _LENGTH,
}
_STRUCTURE_KEYS = {
    "object": frozenset({"fields", "name", "doc", "config"}),
    "list": _LENGTH | {"items"},
    "dict": _LENGTH | {"values"},
    "literal": frozenset({"choices"}),
    "enum": frozenset({"choices", "name"}),
    "union": frozenset({"variants"}),
}
_FIELD_KEYS = ("description", "default", "examples")
_KNOWN_KEYS = frozenset({"type", *_FIELD_KEYS, *_CONSTRAINTS, "fields", "name", "doc", "config", "items", "values", "choices", "variants"})
_CONFIG_CHOICES = {"extra": ("ignore", "forbid", "allow"), "strict": (True, False), "frozen": (True, False)}


@dataclass
class _TypeSet:
    """Tipos vistos num mesmo lugar do exemplo.

    Parâmetros:
        nullable: se apareceu null (ou ausência, no caso de campos).
        members: espécie -> detalhe, na ordem de aparição ("list" -> _TypeSet dos itens; "object" -> _ObjectShape).
    """

    nullable: bool = False
    members: dict[str, object] = field(default_factory=dict)


@dataclass
class _ObjectShape:
    """Campos de um ou mais objetos de exemplo fundidos.

    Parâmetros:
        fields: chave -> tipos vistos, na ordem da primeira aparição.
        seen: chave -> em quantos objetos a chave apareceu.
        count: quantos objetos foram fundidos.
    """

    fields: dict[str, _TypeSet] = field(default_factory=dict)
    seen: dict[str, int] = field(default_factory=dict)
    count: int = 1


class JsonModelBuilder:
    """Cria classes Pydantic a partir de um JSON de exemplo ou de especificação.

    Parâmetros:
        max_depth: máximo de níveis de aninhamento aceitos na entrada.
    """

    @guarded(ConfigurationError)
    def __init__(self, *, max_depth: int = 32) -> None:
        """Confere e guarda max_depth."""
        if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 1:
            raise ConfigurationError("max_depth deve ser inteiro positivo")
        self._max_depth = max_depth

    @guarded()
    def build(
        self,
        source: dict | str,
        name: str | None = None,
        *,
        mode: str = "auto",
        description: str | None = None,
    ) -> type[BaseModel]:
        """Devolve a classe descrita por source; name e description valem para a classe raiz."""
        if not isinstance(mode, str) or mode not in _MODES:
            raise ConfigurationError(f"modo inválido: '{mode}' (use auto, example ou spec)")
        if description is not None and not isinstance(description, str):
            raise ConfigurationError("description deve ser texto")
        if name is not None:
            self._check_class_name(name)
        root = self._load(source)
        self._check_tree(root, "", 1, set())
        if not root:
            raise InvalidInputError("o objeto raiz não tem campos")
        resolved = self._choose_mode(root, mode)
        names: set[str] = set()
        if resolved == "example":
            root_name = name or "Modelo"
            names.add(root_name)
            model = self._example_class(self._infer(root).members["object"], root_name, description, "", names)
        else:
            model = self._spec_root(root, name, description, names)
        logger.info("modelo criado: nome=%s modo=%s classes=%d", model.__name__, resolved, len(names))
        return model

    @guarded(InvalidInputError)
    def _load(self, source: object) -> dict:
        """Devolve source como dict, lendo o texto JSON quando preciso."""
        if not isinstance(source, (dict, str)):
            raise InvalidInputError(f"a entrada deve ser dict ou str JSON, não {type(source).__name__}")
        root = source
        if isinstance(source, str):
            if not source.strip():
                raise InvalidInputError("o JSON está vazio")
            try:
                root = json.loads(source, object_pairs_hook=self._pairs)
            except json.JSONDecodeError as error:
                raise InvalidInputError(f"JSON malformado na linha {error.lineno}, coluna {error.colno}: {error.msg}") from error
            except RecursionError as error:
                raise InvalidInputError(f"aninhamento passa de {self._max_depth} níveis") from error
        if not isinstance(root, dict):
            raise InvalidInputError(f"a raiz deve ser um objeto JSON, não {type(root).__name__}")
        return root

    @staticmethod
    @guarded(InvalidInputError)
    def _pairs(pairs: list[tuple[str, object]]) -> dict:
        """Monta um objeto JSON a partir de pairs, recusando chave repetida."""
        result = {}
        for key, value in pairs:
            if key in result:
                raise InvalidInputError(f"chave repetida no JSON: '{key}'")
            result[key] = value
        return result

    @guarded(InvalidInputError)
    def _check_tree(self, value: object, path: str, depth: int, active_ids: set[int]) -> None:
        """Recusa aninhamento fundo, ciclo, chave não textual e valor de tipo não suportado."""
        if not isinstance(value, (dict, list, tuple)):
            if not isinstance(value, _SCALAR_VALUES):
                raise InvalidInputError(f"valor não suportado em '{path or _ROOT}': {type(value).__name__}")
            return
        if id(value) in active_ids:
            raise InvalidInputError("referência circular na entrada")
        if depth > self._max_depth:
            raise InvalidInputError(f"aninhamento passa de {self._max_depth} níveis")
        active_ids.add(id(value))
        if isinstance(value, dict):
            for key, item in value.items():
                if not isinstance(key, str):
                    raise InvalidInputError(f"chave não textual em '{path or _ROOT}': {key!r}")
                self._check_tree(item, self._join(path, key), depth + 1, active_ids)
        else:
            for item in value:
                self._check_tree(item, f"{path}[]", depth + 1, active_ids)
        active_ids.discard(id(value))

    @guarded(ConfigurationError)
    def _choose_mode(self, root: dict, mode: str) -> str:
        """Devolve "example" ou "spec" para root conforme mode."""
        if mode == "example":
            return "example"
        if "$fields" in root:
            return "spec"
        if mode == "spec":
            for key in root:
                if key.startswith("$"):
                    raise ConfigurationError(f"chave '{key}' só vale no envelope com $fields")
            return "spec"
        if root.get("type") == "object" and isinstance(root.get("properties"), dict):
            raise ConfigurationError(
                "a entrada parece JSON Schema, que não é aceito; use mode='example' para tratá-la como exemplo"
            )
        return "example"

    @guarded(ConfigurationError)
    def _infer(self, value: object) -> _TypeSet:
        """Devolve os tipos de um valor de amostra."""
        if value is None:
            return _TypeSet(nullable=True)
        if isinstance(value, dict):
            shape = _ObjectShape({key: self._infer(item) for key, item in value.items()}, dict.fromkeys(value, 1), 1)
            return _TypeSet(members={"object": shape})
        if isinstance(value, (list, tuple)):
            items = _TypeSet()
            for item in value:
                items = self._merge(items, self._infer(item))
            return _TypeSet(members={"list": items})
        kind = next(kind for cls, kind in _SAMPLE_KINDS if isinstance(value, cls))
        return _TypeSet(members={kind: None})

    @guarded(ConfigurationError)
    def _merge(self, first: _TypeSet, second: _TypeSet) -> _TypeSet:
        """Funde os tipos de dois valores do mesmo lugar."""
        members = dict(first.members)
        for kind, detail in second.members.items():
            if kind == "list" and kind in members:
                members[kind] = self._merge(members[kind], detail)
            elif kind == "object" and kind in members:
                members[kind] = self._merge_shapes(members[kind], detail)
            elif kind not in members:
                members[kind] = detail
        if "int" in members and "float" in members:
            leading = next(kind for kind in members if kind in ("int", "float"))
            dropped = "float" if leading == "int" else "int"
            members = {("float" if kind == leading else kind): detail for kind, detail in members.items() if kind != dropped}
        return _TypeSet(first.nullable or second.nullable, members)

    @guarded(ConfigurationError)
    def _merge_shapes(self, first: _ObjectShape, second: _ObjectShape) -> _ObjectShape:
        """Funde os campos de dois objetos irmãos."""
        fields = dict(first.fields)
        seen = dict(first.seen)
        for key, typeset in second.fields.items():
            fields[key] = self._merge(fields[key], typeset) if key in fields else typeset
            seen[key] = seen.get(key, 0) + second.seen[key]
        return _ObjectShape(fields, seen, first.count + second.count)

    @guarded(ConfigurationError)
    def _example_class(self, shape: _ObjectShape, name: str, doc: str | None, path: str, names: set[str]) -> type[BaseModel]:
        """Cria a classe name a partir dos campos fundidos de shape."""
        entries = []
        for key, typeset in shape.fields.items():
            nullable = typeset.nullable or shape.seen[key] < shape.count
            annotation = self._from_example(replace(typeset, nullable=nullable), key, self._join(path, key), names)
            entries.append((key, annotation, {"default": None} if nullable else {}))
        return self._create(name, doc, {}, entries)

    @guarded(ConfigurationError)
    def _from_example(self, typeset: _TypeSet, key: str, path: str, names: set[str]) -> object:
        """Devolve a anotação de typeset; objetos com campos viram classes nomeadas a partir de key."""
        members = []
        for kind, detail in typeset.members.items():
            if kind == "list":
                members.append(list[self._from_example(detail, key, f"{path}[]", names)])
            elif kind == "object" and not detail.fields:
                members.append(dict[str, Any])
            elif kind == "object":
                members.append(self._example_class(detail, self._class_name(key, names), None, path, names))
            else:
                members.append(_SAMPLE_TYPES[kind])
        return self._with_null(self._union(members) if members else Any, typeset.nullable)

    @guarded(ConfigurationError)
    def _spec_root(self, root: dict, name: str | None, description: str | None, names: set[str]) -> type[BaseModel]:
        """Cria a classe raiz do modo especificação, com ou sem envelope."""
        fields, doc, config, declared = root, None, {}, None
        if "$fields" in root:
            for key in root:
                if key not in _ENVELOPE:
                    raise ConfigurationError(f"chave desconhecida no envelope: '{key}'")
            fields = root["$fields"]
            if "$name" in root:
                self._check_class_name(root["$name"])
                declared = root["$name"]
            if "$description" in root:
                if not isinstance(root["$description"], str):
                    raise ConfigurationError("description deve ser texto")
                doc = root["$description"]
            config = self._config(root.get("$config", {}))
        root_name = name or declared or "Modelo"
        if not isinstance(fields, dict):
            raise ConfigurationError(f"'fields' deve ser um objeto em '{_ROOT}'")
        if not fields:
            raise InvalidInputError("o objeto raiz não tem campos")
        names.add(root_name)
        self._reserve_names(list(fields.values()), "", names)
        return self._spec_class(fields, "", names, root_name, description if description is not None else doc, config)

    @guarded(ConfigurationError)
    def _reserve_names(self, specs: list, path: str, names: set[str]) -> None:
        """Reserva, em pré-ordem, os nomes explícitos de classes e enums de specs."""
        for spec in specs:
            if isinstance(spec, (list, tuple)):
                self._reserve_names(list(spec), f"{path}[]", names)
            elif isinstance(spec, dict) and "type" not in spec:
                self._reserve_names(list(spec.values()), path, names)
            elif isinstance(spec, dict) and isinstance(spec["type"], str):
                word = spec["type"].strip().removesuffix("?").strip().lower()
                if word in ("object", "enum") and "name" in spec:
                    self._check_class_name(spec["name"])
                    if spec["name"] in names:
                        raise ConfigurationError(f"nome de classe repetido: '{spec['name']}'")
                    names.add(spec["name"])
                if word == "object" and isinstance(spec.get("fields"), dict):
                    self._reserve_names(list(spec["fields"].values()), path, names)
                children = [spec[child] for child in ("items", "values") if child in spec]
                if isinstance(spec.get("variants"), (list, tuple)):
                    children.extend(spec["variants"])
                self._reserve_names(children, path, names)

    @guarded(ConfigurationError)
    def _spec_class(
        self, fields: dict, path: str, names: set[str], name: str, doc: str | None, config: dict
    ) -> type[BaseModel]:
        """Cria a classe name com os campos especificados em fields."""
        entries = [self._spec_field(spec, key, self._join(path, key), names) for key, spec in fields.items()]
        return self._create(name, doc, config, entries)

    @guarded(ConfigurationError)
    def _spec_field(self, spec: object, key: str, path: str, names: set[str]) -> tuple[str, object, dict]:
        """Devolve (chave, anotação, opções do Field) do campo key."""
        core, nullable = self._from_spec(spec, key, path, names, "field")
        annotation = self._with_null(core, nullable)
        options = {}
        if isinstance(spec, dict) and "type" in spec:
            if "description" in spec:
                if not isinstance(spec["description"], str):
                    raise ConfigurationError(f"valor inválido para 'description' no campo '{path}': deve ser texto")
                options["description"] = spec["description"]
            if "examples" in spec:
                if not isinstance(spec["examples"], (list, tuple)) or not spec["examples"]:
                    raise ConfigurationError(f"valor inválido para 'examples' no campo '{path}': deve ser lista não vazia")
                options["examples"] = list(spec["examples"])
            if "default" in spec:
                options["default"] = self._default(annotation, spec["default"], path)
        if nullable and "default" not in options:
            options["default"] = None
        return key, annotation, options

    @guarded(ConfigurationError)
    def _default(self, annotation: object, value: object, path: str) -> object:
        """Valida value contra annotation e devolve o valor convertido."""
        try:
            return TypeAdapter(annotation).validate_python(value)
        except ValidationError as error:
            raise ConfigurationError(f"default inválido no campo '{path}': {error.errors()[0]['msg']}") from error

    @guarded(ConfigurationError)
    def _from_spec(self, spec: object, key: str, path: str, names: set[str], level: str) -> tuple[object, bool]:
        """Devolve (anotação sem None, anulável) de spec; level é "field" ou "inner"."""
        if isinstance(spec, str):
            core, nullable, _ = self._parse_expression(spec, path)
            return core, nullable
        if isinstance(spec, (list, tuple)) and len(spec) == 1:
            core, nullable = self._from_spec(spec[0], key, f"{path}[]", names, "inner")
            return list[self._with_null(core, nullable)], False
        if isinstance(spec, dict) and "type" in spec:
            return self._descriptor(spec, key, path, names, level)
        if isinstance(spec, dict) and spec:
            return self._spec_class(spec, path, names, self._class_name(key, names), None, {}), False
        if isinstance(spec, dict):
            raise ConfigurationError(f"objeto sem campos no campo '{path}' (para chave livre use \"dict\")")
        raise ConfigurationError(f"especificação inválida no campo '{path}'")

    @guarded(ConfigurationError)
    def _descriptor(self, spec: dict, key: str, path: str, names: set[str], level: str) -> tuple[object, bool]:
        """Devolve (anotação sem None, anulável) de um descritor com "type"."""
        kind = spec["type"]
        if not isinstance(kind, str):
            raise ConfigurationError(f"especificação inválida no campo '{path}'")
        for name in spec:
            if name not in _KNOWN_KEYS:
                raise ConfigurationError(f"chave desconhecida '{name}' no campo '{path}'")
            if level == "inner" and name in _FIELD_KEYS:
                raise ConfigurationError(f"'{name}' só vale no nível do campo ('{path}')")
        text = kind.strip()
        optional = text.endswith("?")
        word = text.removesuffix("?").strip().lower()
        if word in _STRUCTURE_KEYS:
            base, allowed = word, _STRUCTURE_KEYS[word]
        else:
            core, nullable, base = self._parse_expression(kind, path)
            allowed = _BASE_KEYS.get(base, frozenset())
        for name in spec:
            if name != "type" and name not in _FIELD_KEYS and name not in allowed:
                raise ConfigurationError(f"restrição '{name}' não vale para o tipo '{kind}' no campo '{path}'")
        if word in _STRUCTURE_KEYS:
            core, nullable = self._structure(word, spec, key, path, names)
            nullable = nullable or optional
        constraints = self._constraints(spec, base, path)
        if constraints:
            core = Annotated[core, Field(**constraints)]
        return core, nullable

    @guarded(ConfigurationError)
    def _structure(self, word: str, spec: dict, key: str, path: str, names: set[str]) -> tuple[object, bool]:
        """Devolve (anotação sem None, anulável) dos descritores object, list, dict, literal, enum e union."""
        required = {"object": "fields", "literal": "choices", "enum": "choices", "union": "variants"}.get(word)
        if required and required not in spec:
            raise ConfigurationError(f"falta '{required}' no campo '{path}'")
        if word == "object":
            return self._object(spec, key, path, names), False
        if word in ("list", "dict"):
            child = "items" if word == "list" else "values"
            inner = Any
            if child in spec:
                core, nullable = self._from_spec(spec[child], key, f"{path}[]", names, "inner")
                inner = self._with_null(core, nullable)
            return (list[inner] if word == "list" else dict[str, inner]), False
        if word == "union":
            return self._variants(spec["variants"], key, path, names)
        choices = self._choices(word, spec["choices"], path)
        if word == "literal":
            return Literal[tuple(choices)], False
        name = spec["name"] if "name" in spec else self._class_name(key, names)
        used: set[str] = set()
        return Enum(name, [(self._member_name(value, used), value) for value in choices], type=type(choices[0])), False

    @guarded(ConfigurationError)
    def _object(self, spec: dict, key: str, path: str, names: set[str]) -> type[BaseModel]:
        """Cria a classe de um descritor object."""
        fields = spec["fields"]
        if not isinstance(fields, dict):
            raise ConfigurationError(f"'fields' deve ser um objeto em '{path}'")
        if not fields:
            raise ConfigurationError(f"objeto sem campos no campo '{path}' (para chave livre use \"dict\")")
        if "doc" in spec and not isinstance(spec["doc"], str):
            raise ConfigurationError(f"valor inválido para 'doc' no campo '{path}': deve ser texto")
        name = spec["name"] if "name" in spec else self._class_name(key, names)
        return self._spec_class(fields, path, names, name, spec.get("doc"), self._config(spec.get("config", {})))

    @guarded(ConfigurationError)
    def _variants(self, variants: object, key: str, path: str, names: set[str]) -> tuple[object, bool]:
        """Devolve (união sem None, anulável) das variantes de um descritor union."""
        if not isinstance(variants, (list, tuple)) or len(variants) < 2:
            raise ConfigurationError(f"union precisa de ao menos 2 variantes no campo '{path}'")
        members, nullable = [], False
        for variant in variants:
            core, variant_nullable = self._from_spec(variant, key, path, names, "inner")
            nullable = nullable or variant_nullable
            if core is not None:
                members.append(core)
        return self._union(members), nullable

    @guarded(ConfigurationError)
    def _choices(self, word: str, choices: object, path: str) -> list:
        """Confere os valores fixos de literal ou enum e os devolve como lista."""
        detail = None
        if not isinstance(choices, (list, tuple)) or not choices:
            detail = "deve ser lista não vazia"
        elif word == "literal" and not all(isinstance(value, (str, int)) for value in choices):
            detail = "aceita só str, int ou bool"
        elif word == "enum" and not (
            all(isinstance(value, str) for value in choices)
            or all(isinstance(value, int) and not isinstance(value, bool) for value in choices)
        ):
            detail = "valores devem ser todos str ou todos int"
        elif len({(type(value), value) for value in choices}) != len(choices):
            detail = "valores repetidos"
        if detail:
            raise ConfigurationError(f"choices inválido no campo '{path}': {detail}")
        return list(choices)

    @guarded(ConfigurationError)
    def _constraints(self, spec: dict, base: str | None, path: str) -> dict:
        """Confere e devolve as restrições de spec, convertidas para base."""
        result = {}
        for name in _CONSTRAINTS:
            if name in spec:
                result[name] = self._constraint_value(name, spec[name], base, path)
        lower = [(result[name], name) for name in ("ge", "gt") if name in result]
        upper = [result[name] for name in ("le", "lt") if name in result]
        if lower and upper and max(lower)[0] > min(upper):
            raise ConfigurationError(f"valor inválido para '{max(lower)[1]}' no campo '{path}': limite inferior acima do superior")
        if result.get("min_length", 0) > result.get("max_length", result.get("min_length", 0)):
            raise ConfigurationError(f"valor inválido para 'min_length' no campo '{path}': maior que max_length")
        return result

    @guarded(ConfigurationError)
    def _constraint_value(self, name: str, value: object, base: str | None, path: str) -> object:
        """Confere o valor da restrição name e o devolve convertido para base."""
        detail = None
        if name in _NUMERIC:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                detail = "deve ser número"
            elif name == "multiple_of" and value <= 0:
                detail = "deve ser maior que zero"
            elif base == "decimal":
                value = Decimal(str(value))
        elif name == "pattern":
            if not isinstance(value, str):
                detail = "deve ser texto"
            else:
                try:
                    TypeAdapter(Annotated[str, Field(pattern=value)])
                except Exception as error:
                    detail = f"regex recusada ({type(error).__name__})"
        else:
            minimum = 1 if name == "max_digits" else 0
            if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
                detail = f"deve ser inteiro >= {minimum}"
        if detail:
            raise ConfigurationError(f"valor inválido para '{name}' no campo '{path}': {detail}")
        return value

    @guarded(ConfigurationError)
    def _parse_expression(self, text: str, path: str) -> tuple[object, bool, str | None]:
        """Lê uma expressão de tipo e devolve (anotação sem None, anulável, base)."""
        tokens = _TOKENS.findall(text)
        for token in tokens:
            if not _IDENTIFIER.fullmatch(token) and token not in ("[", "]", "|", "?", ","):
                raise ConfigurationError(f"expressão de tipo inválida '{text}' no campo '{path}'")
        members, nullable = self._parse_union(tokens, text, path)
        if tokens:
            raise ConfigurationError(f"expressão de tipo inválida '{text}' no campo '{path}'")
        cores = []
        for core, base in members:
            if core not in cores:
                cores.append(core)
        base = members[0][1] if len(cores) == 1 else ("null" if not cores else None)
        return self._union(cores), nullable, base

    @guarded(ConfigurationError)
    def _parse_union(self, tokens: list[str], text: str, path: str) -> tuple[list[tuple[object, str]], bool]:
        """Consome de tokens termos separados por "|" e devolve ([(anotação, base)], anulável)."""
        members, nullable = [], False
        while True:
            core, base, term_nullable = self._parse_atom(tokens, text, path)
            nullable = nullable or term_nullable
            if core is not None:
                members.append((core, base))
            if not tokens or tokens[0] != "|":
                return members, nullable
            tokens.pop(0)

    @guarded(ConfigurationError)
    def _parse_atom(self, tokens: list[str], text: str, path: str) -> tuple[object, str, bool]:
        """Consome de tokens um termo e devolve (anotação ou None, base, anulável)."""
        if not tokens or not _IDENTIFIER.fullmatch(tokens[0]):
            raise ConfigurationError(f"expressão de tipo inválida '{text}' no campo '{path}'")
        word = tokens.pop(0)
        lower = word.lower()
        nullable = False
        if lower in ("list", "dict"):
            inner = Any
            if tokens and tokens[0] == "[":
                tokens.pop(0)
                if lower == "dict" and len(tokens) > 1 and tokens[1] == "," and _IDENTIFIER.fullmatch(tokens[0]):
                    if tokens[0].lower() not in ("str", "string"):
                        raise ConfigurationError(f"chave de dict deve ser str no campo '{path}'")
                    del tokens[:2]
                members, inner_nullable = self._parse_union(tokens, text, path)
                inner = self._with_null(self._union([core for core, _ in members]), inner_nullable)
                if not tokens or tokens.pop(0) != "]":
                    raise ConfigurationError(f"expressão de tipo inválida '{text}' no campo '{path}'")
            core, base = (list[inner] if lower == "list" else dict[str, inner]), lower
        elif lower in ("null", "none"):
            core, base, nullable = None, "null", True
        elif lower in _SCALARS:
            core, base = _SCALARS[lower]
        else:
            raise ConfigurationError(f"tipo desconhecido '{word}' no campo '{path}'")
        if tokens and tokens[0] == "?":
            tokens.pop(0)
            nullable = True
        return core, base, nullable

    @guarded(ConfigurationError)
    def _config(self, config: object) -> dict:
        """Confere config (extra, strict, frozen) e a devolve como dict."""
        if not isinstance(config, dict):
            raise ConfigurationError(f"config inválida: '{config}'")
        for key, value in config.items():
            choices = _CONFIG_CHOICES.get(key, ())
            if not any(type(value) is type(choice) and value == choice for choice in choices):
                raise ConfigurationError(f"config inválida: '{key}'")
        return dict(config)

    @guarded(ConfigurationError)
    def _create(self, name: str, doc: str | None, config: dict, entries: list[tuple[str, object, dict]]) -> type[BaseModel]:
        """Cria a classe name com os campos (chave, anotação, opções) de entries."""
        used: set[str] = set()
        definitions = {}
        for key, annotation, options in entries:
            field_name = self._field_name(key, used)
            if field_name != key:
                options = {"alias": key, **options}
            definitions[field_name] = (annotation, Field(**options))
        try:
            return create_model(
                name,
                __doc__=doc,
                __config__=ConfigDict(
                    validate_by_name=True,
                    validate_by_alias=True,
                    serialize_by_alias=True,
                    protected_namespaces=(),
                    **config,
                ),
                **definitions,
            )
        except Exception as error:
            raise ConfigurationError(f"não foi possível criar a classe '{name}': {error}") from error

    @guarded(ConfigurationError)
    def _check_class_name(self, name: object) -> None:
        """Recusa nome de classe explícito fora de ^[A-Za-z_][A-Za-z0-9_]{0,63}$ ou reservado."""
        if not isinstance(name, str) or not _CLASS_NAME.fullmatch(name) or keyword.iskeyword(name):
            raise ConfigurationError(f"nome de classe inválido: '{name}'")

    @guarded(ConfigurationError)
    def _class_name(self, key: str, names: set[str]) -> str:
        """Deriva de key um nome de classe em PascalCase ainda livre em names e o reserva."""
        pieces = re.split(r"[^A-Za-z0-9]+", self._ascii(key))
        text = "".join(piece[0].upper() + piece[1:] for piece in pieces if piece)
        if not text or text[0].isdigit():
            text = f"Modelo{text}"
        return self._unique(text, names, "")

    @guarded(ConfigurationError)
    def _field_name(self, key: str, used: set[str]) -> str:
        """Deriva de key um nome de campo Python ainda livre em used e o reserva."""
        text = self._identifier(key)
        if not text or text[0].isdigit():
            text = f"campo_{text}" if text else "campo"
        if keyword.iskeyword(text) or hasattr(BaseModel, text):
            text = f"{text}_"
        return self._unique(text, used, "_")

    @guarded(ConfigurationError)
    def _member_name(self, value: str | int, used: set[str]) -> str:
        """Deriva de value um nome de membro de enum ainda livre em used e o reserva."""
        text = self._identifier(str(value)).upper()
        if not text or text[0].isdigit():
            text = f"VALOR_{text}" if text else "VALOR"
        return self._unique(text, used, "_")

    @guarded(ConfigurationError)
    def _identifier(self, text: str) -> str:
        """Troca por "_" o que não for [A-Za-z0-9_] no ASCII de text, sem "_" repetido nas pontas."""
        return re.sub(r"_+", "_", re.sub(r"[^A-Za-z0-9_]", "_", self._ascii(text))).strip("_")

    @staticmethod
    @guarded(ConfigurationError)
    def _ascii(text: str) -> str:
        """Devolve text em ASCII, decompondo acentos (NFKD)."""
        return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()

    @staticmethod
    @guarded(ConfigurationError)
    def _unique(name: str, used: set[str], joiner: str) -> str:
        """Devolve name, ou name + joiner + 2, 3..., o primeiro livre em used, e o reserva."""
        candidate, number = name, 2
        while candidate in used:
            candidate = f"{name}{joiner}{number}"
            number += 1
        used.add(candidate)
        return candidate

    @staticmethod
    @guarded(ConfigurationError)
    def _union(members: list) -> object:
        """Une members sem repetição; vazio vira None e qualquer Any vira Any."""
        unique = []
        for member in members:
            if member not in unique:
                unique.append(member)
        if not unique:
            return None
        if any(member is Any for member in unique):
            return Any
        return unique[0] if len(unique) == 1 else Union[tuple(unique)]

    @staticmethod
    @guarded(ConfigurationError)
    def _with_null(core: object, nullable: bool) -> object:
        """Acrescenta None ao fim de core quando nullable; None e Any ficam como estão."""
        if not nullable or core is None or core is Any:
            return core
        return Union[core, None]

    @staticmethod
    @guarded(ConfigurationError)
    def _join(path: str, key: str) -> str:
        """Devolve o caminho do campo key dentro de path."""
        return f"{path}.{key}" if path else key


@guarded()
def json_to_model(
    source: dict | str,
    name: str | None = None,
    *,
    mode: str = "auto",
    description: str | None = None,
) -> type[BaseModel]:
    """Atalho para JsonModelBuilder().build(source, name, mode=mode, description=description)."""
    return JsonModelBuilder().build(source, name, mode=mode, description=description)


if __name__ == "__main__":
    from deep_agents.applications.parser.errors import ParserError
    from deep_agents.applications.parser.tasks.comment_analysis import AnaliseComentario
    from deep_agents.applications.parser.test.json_to_model_cases import C1, C2, C3

    pedido = json_to_model(C1, "Pedido")
    assert pedido.model_validate(C1).model_dump() == C1
    assert sorted(pedido.model_json_schema()["$defs"]) == ["Cliente", "Endereco"]
    produto = json_to_model(C2, "Produto")
    produto.model_validate(C2)
    assert produto.model_json_schema()["$defs"]["Avaliacoes"]["required"] == ["nota", "tags"]
    assert json_to_model(C3).model_json_schema() == AnaliseComentario.model_json_schema()
    failures = [
        (InvalidInputError, ('{"a": 1,}',)),
        (ConfigurationError, ({"a": 1}, "meu modelo")),
        (ConfigurationError, ({"a": 1}, "class")),
    ]
    for expected, arguments in failures:
        try:
            json_to_model(*arguments)
        except ParserError as error:
            assert type(error) is expected, (expected, error)
        else:
            raise AssertionError(f"deveria levantar {expected.__name__}")
    print("json_to_model: ok")
