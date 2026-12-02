"""Casos do contrato de json_to_model: entrada, classe equivalente e erro esperado.

Como testar, na raiz do repositório (sem API):
    uv run python deep_agents/applications/parser/test/json_to_model_cases.py

Confere: E01–E31, S01–S21 e C1–C3 (model_json_schema() da classe gerada igual ao da classe escrita à mão),
X01–X39 (tipo da exceção) e B01–B05 (comportamento, inclusive TextParser.parse com ScriptedModel).
As classes equivalentes não têm docstring porque ela entraria no schema como "description".
Esperado: "99 de 99 casos passaram" e, na última linha, "json_to_model_cases: ok". Os logs ficam desligados.
"""

import json
import logging
import sys
from collections.abc import Callable
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum
from functools import partial
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pydantic import AnyUrl, BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from deep_agents.applications.parser.errors import ConfigurationError, InvalidInputError, ParserError, guarded
from deep_agents.applications.parser.json_to_model import EMAIL_PATTERN, JsonModelBuilder, json_to_model
from deep_agents.applications.parser.tasks.comment_analysis import AnaliseComentario

Email = Annotated[str, StringConstraints(pattern=EMAIL_PATTERN)]

C1 = {
    "numero": 1042,
    "pago": True,
    "total": 199.9,
    "cupom": None,
    "cliente": {
        "nome": "Ana Souza",
        "email": "ana@exemplo.com",
        "endereco": {"rua": "Rua A", "numero": "12B", "complemento": None},
    },
}

C2 = {
    "produto": "Fone X",
    "avaliacoes": [
        {"autor": "ana", "nota": 5, "tags": ["som", "bateria"], "resposta": {"texto": "Obrigado!", "data": "2024-05-02"}},
        {"autor": "bia", "nota": 3.5, "tags": [], "verificada": True},
        {"autor": None, "nota": 1, "tags": ["entrega"], "resposta": None},
    ],
}

C3 = {
    "$name": "AnaliseComentario",
    "$description": "Análise estruturada de um comentário ou texto de opinião.",
    "$fields": {
        "sentimento_geral": {
            "type": "literal",
            "choices": ["positivo", "negativo", "neutro", "misto"],
            "description": "Sentimento predominante do texto inteiro",
        },
        "score_sentimento": {
            "type": "float",
            "ge": -1,
            "le": 1,
            "description": "De -1 (muito negativo) a 1 (muito positivo)",
        },
        "confianca": {"type": "float", "ge": 0, "le": 1, "description": "Confiança da classificação, de 0 a 1"},
        "emocoes": {"type": "list[str]", "description": "Emoções percebidas, ex.: alegria, frustração, raiva, surpresa"},
        "intencao": {
            "type": "literal",
            "choices": ["elogio", "reclamacao", "duvida", "sugestao", "relato", "outro"],
            "description": "O que a pessoa quer com o comentário",
        },
        "pontos_levantados": {
            "type": "list",
            "description": "Todos os pontos que a pessoa levantou, um por item",
            "items": {
                "type": "object",
                "name": "PontoLevantado",
                "doc": "Um ponto específico que a pessoa mencionou no texto.",
                "fields": {
                    "ponto": {"type": "str", "description": "O ponto em poucas palavras, ex.: 'entrega atrasada'"},
                    "aspecto": {
                        "type": "str",
                        "description": "Categoria do ponto, ex.: preço, entrega, atendimento, qualidade, usabilidade",
                    },
                    "sentimento": {
                        "type": "literal",
                        "choices": ["positivo", "negativo", "neutro"],
                        "description": "Sentimento da pessoa sobre ESTE ponto",
                    },
                    "trecho": {"type": "str", "description": "Trecho do texto original que sustenta o ponto"},
                },
            },
        },
        "urgencia": {
            "type": "literal",
            "choices": ["baixa", "media", "alta"],
            "description": "Quão urgente é responder ou agir",
        },
        "risco_churn": {
            "type": "bool",
            "description": "True se a pessoa ameaça cancelar, trocar de empresa ou não comprar de novo",
        },
        "precisa_resposta": {"type": "bool", "description": "True se o comentário pede uma resposta da empresa"},
        "idioma": {"type": "str", "description": "Código do idioma do texto, ex.: pt, en, es, it"},
        "resumo": {"type": "str", "description": "Resumo do comentário em uma frase"},
        "sugestao_resposta": {
            "type": "str?",
            "description": "Sugestão curta de resposta à pessoa, ou null se não precisar de resposta",
        },
    },
}

E26 = {"first-name": "Ana", "class": "x", "1º lugar": True, "json": 1, "_id": 7, "a b": 1, "a_b": 2}

S05 = {
    "$fields": {
        "dia": "date",
        "quando": "datetime",
        "hora": "time",
        "duracao": "timedelta",
        "id": "uuid",
        "site": "url",
        "email": "email",
        "preco": "decimal",
    }
}

S10 = {
    "$fields": {
        "score": {"type": "float", "ge": -1, "le": 1, "description": "De -1 a 1"},
        "qtd": {"type": "int", "gt": 0, "multiple_of": 2},
        "preco": {"type": "decimal", "ge": 0, "max_digits": 10, "decimal_places": 2},
    }
}

S17 = {
    "$name": "Contato",
    "$description": "Um contato.",
    "$config": {"extra": "forbid", "frozen": True},
    "$fields": {"first-name": "str"},
}


@guarded()
def e01() -> type[BaseModel]:
    """Classe equivalente de E01."""

    class Modelo(BaseModel):
        nome: str

    return Modelo


@guarded()
def e02() -> type[BaseModel]:
    """Classe equivalente de E02."""

    class Modelo(BaseModel):
        idade: int

    return Modelo


@guarded()
def e03() -> type[BaseModel]:
    """Classe equivalente de E03 e E04."""

    class Modelo(BaseModel):
        nota: float

    return Modelo


@guarded()
def e05() -> type[BaseModel]:
    """Classe equivalente de E05."""

    class Modelo(BaseModel):
        ativo: bool

    return Modelo


@guarded()
def e06() -> type[BaseModel]:
    """Classe equivalente de E06."""

    class Modelo(BaseModel):
        apelido: Any = None

    return Modelo


@guarded()
def e07() -> type[BaseModel]:
    """Classe equivalente de E07."""

    class Modelo(BaseModel):
        vazio: str

    return Modelo


@guarded()
def e08() -> type[BaseModel]:
    """Classe equivalente de E08."""

    class Modelo(BaseModel):
        criado_em: str
        id: str
        email: str
        site: str

    return Modelo


@guarded()
def e09() -> type[BaseModel]:
    """Classe equivalente de E09."""

    class Modelo(BaseModel):
        quando: datetime
        dia: date
        hora: time
        preco: Decimal
        id: UUID

    return Modelo


@guarded()
def e10() -> type[BaseModel]:
    """Classe equivalente de E10."""

    class Modelo(BaseModel):
        tags: list[str]

    return Modelo


@guarded()
def e11() -> type[BaseModel]:
    """Classe equivalente de E11."""

    class Modelo(BaseModel):
        valores: list[float]

    return Modelo


@guarded()
def e12() -> type[BaseModel]:
    """Classe equivalente de E12."""

    class Modelo(BaseModel):
        valores: list[float | str | None]

    return Modelo


@guarded()
def e13() -> type[BaseModel]:
    """Classe equivalente de E13."""

    class Modelo(BaseModel):
        flags: list[bool | int]

    return Modelo


@guarded()
def e14() -> type[BaseModel]:
    """Classe equivalente de E14."""

    class Modelo(BaseModel):
        itens: list[Any]

    return Modelo


@guarded()
def e15() -> type[BaseModel]:
    """Classe equivalente de E15."""

    class Modelo(BaseModel):
        nulos: list[Any]

    return Modelo


@guarded()
def e16() -> type[BaseModel]:
    """Classe equivalente de E16."""

    class Modelo(BaseModel):
        matriz: list[list[int]]

    return Modelo


@guarded()
def e17() -> type[BaseModel]:
    """Classe equivalente de E17."""

    class Modelo(BaseModel):
        matriz: list[list[float]]

    return Modelo


@guarded()
def e18() -> type[BaseModel]:
    """Classe equivalente de E18."""

    class Modelo(BaseModel):
        meta: dict[str, Any]

    return Modelo


@guarded()
def e19() -> type[BaseModel]:
    """Classe equivalente de E19."""

    class Modelo(BaseModel):
        blocos: list[dict[str, Any]]

    return Modelo


@guarded()
def e20() -> type[BaseModel]:
    """Classe equivalente de E20."""

    class Valor(BaseModel):
        a: int | str

    class Modelo(BaseModel):
        valor: list[Valor]

    return Modelo


@guarded()
def e21() -> type[BaseModel]:
    """Classe equivalente de E21."""

    class Contatos(BaseModel):
        tel: str

    class Modelo(BaseModel):
        contatos: list[str | Contatos]

    return Modelo


@guarded()
def e22() -> type[BaseModel]:
    """Classe equivalente de E22."""

    class Cliente(BaseModel):
        nome: str

    class Modelo(BaseModel):
        cliente: Cliente

    return Modelo


@guarded()
def e23() -> type[BaseModel]:
    """Classe equivalente de E23."""

    class Itens(BaseModel):
        sku: str
        qtd: int | None = None
        obs: str | None = None

    class Modelo(BaseModel):
        itens: list[Itens]

    return Modelo


@guarded()
def e24() -> type[BaseModel]:
    """Classe equivalente de E24."""

    class Blocos(BaseModel):
        a: int | None = None

    class Modelo(BaseModel):
        blocos: list[Blocos]

    return Modelo


@guarded()
def e25() -> type[BaseModel]:
    """Classe equivalente de E25."""

    class End(BaseModel):
        rua: str | None = None
        num: int | None = None

    class Pessoas(BaseModel):
        end: End | None = None

    class Modelo(BaseModel):
        pessoas: list[Pessoas]

    return Modelo


@guarded()
def e26() -> type[BaseModel]:
    """Classe equivalente de E26."""

    class Modelo(BaseModel):
        first_name: str = Field(alias="first-name")
        class_: str = Field(alias="class")
        campo_1o_lugar: bool = Field(alias="1º lugar")
        json_: int = Field(alias="json")
        id: int = Field(alias="_id")
        a_b: int = Field(alias="a b")
        a_b_2: int = Field(alias="a_b")

    return Modelo


@guarded()
def e27() -> type[BaseModel]:
    """Classe equivalente de E27."""

    class Cliente(BaseModel):
        nome: str

    class Pedido2(BaseModel):
        cliente: Cliente

    class Cliente2(BaseModel):
        id: int

    class Pedido(BaseModel):
        pedido: Pedido2
        cliente: Cliente2

    return Pedido


@guarded()
def e28() -> type[BaseModel]:
    """Classe equivalente de E28."""

    class EnderecoDeEntrega(BaseModel):
        rua: str

    class Modelo2via(BaseModel):
        n: int

    class Modelo(BaseModel):
        endereco_de_entrega: EnderecoDeEntrega = Field(alias="endereço de entrega")
        campo_2via: Modelo2via = Field(alias="2via")

    return Modelo


@guarded()
def e29() -> type[BaseModel]:
    """Classe equivalente de E29."""

    class Coisa(BaseModel):
        """Uma coisa."""

        a: int

    return Coisa


@guarded()
def e30() -> type[BaseModel]:
    """Classe equivalente de E30."""

    class Modelo(BaseModel):
        idade: str

    return Modelo


@guarded()
def e31() -> type[BaseModel]:
    """Classe equivalente de E31."""

    class Modelo(BaseModel):
        id: int = Field(alias="$id")
        fields_x: int = Field(alias="$fields_x")

    return Modelo


@guarded()
def s01() -> type[BaseModel]:
    """Classe equivalente de S01."""

    class Modelo(BaseModel):
        nome: str
        idade: int
        altura: float
        ativo: bool

    return Modelo


@guarded()
def s02() -> type[BaseModel]:
    """Classe equivalente de S02."""

    class Modelo(BaseModel):
        a: str
        b: int
        c: float
        d: bool

    return Modelo


@guarded()
def s03() -> type[BaseModel]:
    """Classe equivalente de S03."""

    class Modelo(BaseModel):
        apelido: str | None = None

    return Modelo


@guarded()
def s04() -> type[BaseModel]:
    """Classe equivalente de S04."""

    class Modelo(BaseModel):
        x: int | str
        y: int | str | None = None
        z: None = None
        w: Any
        v: Any = None

    return Modelo


@guarded()
def s05() -> type[BaseModel]:
    """Classe equivalente de S05."""

    class Modelo(BaseModel):
        dia: date
        quando: datetime
        hora: time
        duracao: timedelta
        id: UUID
        site: AnyUrl
        email: Email
        preco: Decimal

    return Modelo


@guarded()
def s06() -> type[BaseModel]:
    """Classe equivalente de S06."""

    class Modelo(BaseModel):
        a: list[str]
        b: list[int]
        c: list[Any]
        d: list[list[float]]
        e: list[str] = Field(min_length=1, max_length=5)
        f: list[int | None]

    return Modelo


@guarded()
def s07() -> type[BaseModel]:
    """Classe equivalente de S07."""

    class Modelo(BaseModel):
        a: dict[str, Any]
        b: dict[str, int]
        c: dict[str, float]
        d: dict[str, str] = Field(max_length=10)

    return Modelo


@guarded()
def s08() -> type[BaseModel]:
    """Classe equivalente de S08."""

    class Modelo(BaseModel):
        urgencia: Literal["baixa", "media", "alta"]
        nivel: Literal[1, 2, 3] | None = None

    return Modelo


@guarded()
def s09() -> type[BaseModel]:
    """Classe equivalente de S09."""

    class Cor(str, Enum):
        VERDE = "verde"
        AZUL_CLARO = "azul claro"

    class Prioridade(int, Enum):
        VALOR_1 = 1
        VALOR_2 = 2

    class Modelo(BaseModel):
        cor: Cor
        prioridade: Prioridade

    return Modelo


@guarded()
def s10() -> type[BaseModel]:
    """Classe equivalente de S10."""

    class Modelo(BaseModel):
        score: float = Field(ge=-1, le=1, description="De -1 a 1")
        qtd: int = Field(gt=0, multiple_of=2)
        preco: Decimal = Field(ge=Decimal("0"), max_digits=10, decimal_places=2)

    return Modelo


@guarded()
def s11() -> type[BaseModel]:
    """Classe equivalente de S11."""

    class Modelo(BaseModel):
        sigla: str = Field(min_length=2, max_length=3, pattern="^[A-Z]+$")
        contato: Annotated[Email, Field(max_length=80)] | None = None

    return Modelo


@guarded()
def s12() -> type[BaseModel]:
    """Classe equivalente de S12."""

    class Modelo(BaseModel):
        pagina: int = Field(default=1, ge=1)
        ordem: str | None = "asc"
        tags: list[str] = []
        inicio: date = date(2024, 1, 1)
        cidade: str = Field(examples=["Recife", "Natal"])

    return Modelo


@guarded()
def s13() -> type[BaseModel]:
    """Classe equivalente de S13."""

    class Cliente(BaseModel):
        nome: str
        email: Email | None = None

    class Modelo(BaseModel):
        cliente: Cliente

    return Modelo


@guarded()
def s14() -> type[BaseModel]:
    """Classe equivalente de S14."""

    class Endereco(BaseModel):
        """Endereço de entrega."""

        model_config = ConfigDict(extra="forbid")

        rua: str
        type: str

    class Modelo(BaseModel):
        entrega: Endereco | None = Field(default=None, description="Onde entregar")

    return Modelo


@guarded()
def s15() -> type[BaseModel]:
    """Classe equivalente de S15."""

    class Itens(BaseModel):
        sku: str
        qtd: int = Field(ge=1)

    class Modelo(BaseModel):
        itens: list[Itens]

    return Modelo


@guarded()
def s16() -> type[BaseModel]:
    """Classe equivalente de S16."""

    class Destino(BaseModel):
        rua: str

    class Destino2(BaseModel):
        cep: str

    class Modelo(BaseModel):
        destino: Destino | Destino2 | None = None

    return Modelo


@guarded()
def s17() -> type[BaseModel]:
    """Classe equivalente de S17."""

    class Contato(BaseModel):
        """Um contato."""

        model_config = ConfigDict(extra="forbid", frozen=True)

        first_name: str = Field(alias="first-name")

    return Contato


@guarded()
def s18() -> type[BaseModel]:
    """Classe equivalente de S18."""

    class Modelo(BaseModel):
        idade: int

    return Modelo


@guarded()
def s19() -> type[BaseModel]:
    """Classe equivalente de S19."""

    class B(BaseModel):
        x: int

    return B


@guarded()
def s20() -> type[BaseModel]:
    """Classe equivalente de S20."""

    class Modelo(BaseModel):
        codigos: list[Annotated[str, Field(max_length=4)]]

    return Modelo


@guarded()
def s21() -> type[BaseModel]:
    """Classe equivalente de S21."""

    class Mapa(BaseModel):
        x: int

    class Modelo(BaseModel):
        mapa: dict[str, Mapa]

    return Modelo


@guarded()
def c1() -> type[BaseModel]:
    """Classe equivalente de C1."""

    class Endereco(BaseModel):
        rua: str
        numero: str
        complemento: Any = None

    class Cliente(BaseModel):
        nome: str
        email: str
        endereco: Endereco

    class Pedido(BaseModel):
        numero: int
        pago: bool
        total: float
        cupom: Any = None
        cliente: Cliente

    return Pedido


@guarded()
def c2() -> type[BaseModel]:
    """Classe equivalente de C2."""

    class Resposta(BaseModel):
        texto: str
        data: str

    class Avaliacoes(BaseModel):
        autor: str | None = None
        nota: float
        tags: list[str]
        resposta: Resposta | None = None
        verificada: bool | None = None

    class Produto(BaseModel):
        produto: str
        avaliacoes: list[Avaliacoes]

    return Produto


@guarded()
def c3() -> type[BaseModel]:
    """Classe equivalente de C3: a AnaliseComentario de tasks/comment_analysis.py."""
    return AnaliseComentario


@guarded()
def same_schema(source: dict | str, equivalent: Callable[[], type[BaseModel]], **call: object) -> bool:
    """Diz se a classe gerada de source tem o mesmo JSON Schema que a classe de equivalent."""
    generated = json_to_model(source, **call).model_json_schema()
    expected = equivalent().model_json_schema()
    if generated != expected:
        print(f"  gerado:   {json.dumps(generated, ensure_ascii=False, sort_keys=True)}", flush=True)
        print(f"  esperado: {json.dumps(expected, ensure_ascii=False, sort_keys=True)}", flush=True)
    return generated == expected


@guarded()
def raises(expected: type[ParserError], call: Callable, *args: object, **kwargs: object) -> bool:
    """Diz se call(*args, **kwargs) levanta exatamente expected."""
    try:
        call(*args, **kwargs)
    except ParserError as error:
        return type(error) is expected
    return False


@guarded()
def nested(levels: int) -> dict:
    """Devolve um dict aninhado em levels níveis."""
    data = {"v": 1}
    for _ in range(levels - 1):
        data = {"n": data}
    return data


@guarded()
def cycle() -> dict:
    """Devolve um dict que contém a si mesmo."""
    data = {}
    data["a"] = data
    return data


@guarded()
def x08() -> bool:
    """d40 falha com o limite padrão e funciona com max_depth=50."""
    data = nested(40)
    built = JsonModelBuilder(max_depth=50).build(data)
    return raises(InvalidInputError, json_to_model, data) and issubclass(built, BaseModel)


@guarded()
def x14() -> bool:
    """Nome de classe com espaço e nome reservado são recusados."""
    return raises(ConfigurationError, json_to_model, {"a": 1}, "meu modelo") and raises(
        ConfigurationError, json_to_model, {"a": 1}, "class"
    )


@guarded()
def b01() -> bool:
    """A classe de E26 devolve as chaves originais e também valida pelos nomes Python."""
    model = json_to_model(E26)
    dumped = model.model_validate(E26).model_dump()
    by_name = model(first_name="Ana", class_="x", campo_1o_lugar=True, json_=1, id=7, a_b=1, a_b_2=2)
    return list(dumped.items()) == list(E26.items()) and isinstance(by_name, model)


@guarded()
def b02() -> bool:
    """A classe de S05 serializa url, decimal e timedelta como o contrato diz."""
    model = json_to_model(S05)
    instance = model(
        dia="2024-05-01",
        quando="2024-05-01T10:00:00",
        hora="10:00",
        duracao="P1D",
        id="1b4e28ba-2fa1-11d2-883f-0016d3cca427",
        site="https://exemplo.com",
        email="ana@exemplo.com",
        preco="1.50",
    )
    dumped = instance.model_dump(mode="json")
    return dumped["site"] == "https://exemplo.com/" and dumped["preco"] == "1.50" and dumped["duracao"] == "P1D"


@guarded()
def b03() -> bool:
    """Cada chamada cria uma classe nova."""
    return json_to_model({"a": 1}) is not json_to_model({"a": 1})


@guarded()
def b04() -> bool:
    """A classe de S10 recusa score=2 com ValidationError do Pydantic."""
    model = json_to_model(S10)
    try:
        model(score=2, qtd=2, preco="1.00")
    except ValidationError:
        return True
    return False


@guarded()
def b05() -> bool:
    """A classe de S17 funciona em TextParser.parse com o modelo de roteiro."""
    from deep_agents.applications.parser.parser import ParserConfig, TextParser
    from deep_agents.applications.parser.test.fakes import ScriptedModel, tool_reply

    model = json_to_model(S17)
    scripted = ScriptedModel(replies=[tool_reply("Contato", {"first-name": "Ana"})])
    parser = TextParser(ParserConfig(model="openai:falso"), model=scripted)
    return parser.parse("Ana", "Extraia.", model) == {"first-name": "Ana"}


@guarded()
def all_cases() -> list[tuple[str, Callable[[], bool]]]:
    """Lista todos os casos do contrato na ordem das seções 9 e 10."""
    ci = ConfigurationError
    ii = InvalidInputError
    return [
        ("E01", partial(same_schema, {"nome": "Ana"}, e01)),
        ("E02", partial(same_schema, {"idade": 30}, e02)),
        ("E03", partial(same_schema, {"nota": 9.5}, e03)),
        ("E04", partial(same_schema, '{"nota": 10.0}', e03)),
        ("E05", partial(same_schema, {"ativo": True}, e05)),
        ("E06", partial(same_schema, {"apelido": None}, e06)),
        ("E07", partial(same_schema, {"vazio": ""}, e07)),
        (
            "E08",
            partial(
                same_schema,
                {
                    "criado_em": "2024-05-01T10:00:00Z",
                    "id": "1b4e28ba-2fa1-11d2-883f-0016d3cca427",
                    "email": "ana@exemplo.com",
                    "site": "https://exemplo.com",
                },
                e08,
            ),
        ),
        (
            "E09",
            partial(
                same_schema,
                {
                    "quando": datetime(2024, 5, 1, 10, 0),
                    "dia": date(2024, 5, 1),
                    "hora": time(10, 0),
                    "preco": Decimal("9.90"),
                    "id": UUID("1b4e28ba-2fa1-11d2-883f-0016d3cca427"),
                },
                e09,
            ),
        ),
        ("E10", partial(same_schema, {"tags": ["a", "b"]}, e10)),
        ("E11", partial(same_schema, {"valores": [1, 2.5]}, e11)),
        ("E12", partial(same_schema, {"valores": [1, "a", 2.5, None]}, e12)),
        ("E13", partial(same_schema, {"flags": [True, 1]}, e13)),
        ("E14", partial(same_schema, {"itens": []}, e14)),
        ("E15", partial(same_schema, {"nulos": [None, None]}, e15)),
        ("E16", partial(same_schema, {"matriz": [[1, 2], [3]]}, e16)),
        ("E17", partial(same_schema, {"matriz": [[], [1.5]]}, e17)),
        ("E18", partial(same_schema, {"meta": {}}, e18)),
        ("E19", partial(same_schema, {"blocos": [{}, {}]}, e19)),
        ("E20", partial(same_schema, {"valor": [{"a": 1}, {"a": "x"}]}, e20)),
        ("E21", partial(same_schema, {"contatos": ["ana@x.com", {"tel": "123"}]}, e21)),
        ("E22", partial(same_schema, {"cliente": {"nome": "Ana"}}, e22)),
        (
            "E23",
            partial(
                same_schema,
                {"itens": [{"sku": "A1", "qtd": 1}, {"sku": "B2", "obs": "frágil"}, {"sku": "C3", "qtd": None}]},
                e23,
            ),
        ),
        ("E24", partial(same_schema, {"blocos": [{}, {"a": 1}]}, e24)),
        (
            "E25",
            partial(same_schema, {"pessoas": [{"end": {"rua": "A"}}, {"end": {"num": 1}}, {"end": None}]}, e25),
        ),
        ("E26", partial(same_schema, E26, e26)),
        (
            "E27",
            partial(same_schema, {"pedido": {"cliente": {"nome": "Ana"}}, "cliente": {"id": 1}}, e27, name="Pedido"),
        ),
        ("E28", partial(same_schema, {"endereço de entrega": {"rua": "A"}, "2via": {"n": 1}}, e28)),
        ("E29", partial(same_schema, {"a": 1}, e29, name="Coisa", description="Uma coisa.")),
        ("E30", partial(same_schema, {"idade": "int"}, e30)),
        ("E31", partial(same_schema, {"$id": 1, "$fields_x": 2}, e31)),
        (
            "S01",
            partial(same_schema, {"$fields": {"nome": "str", "idade": "int", "altura": "float", "ativo": "bool"}}, s01),
        ),
        (
            "S02",
            partial(same_schema, {"$fields": {"a": "string", "b": "Integer", "c": "NUMBER", "d": "boolean"}}, s02),
        ),
        ("S03", partial(same_schema, {"$fields": {"apelido": "str?"}}, s03)),
        (
            "S04",
            partial(
                same_schema,
                {"$fields": {"x": "int | str", "y": "int? | str", "z": "null", "w": "any", "v": "any?"}},
                s04,
            ),
        ),
        ("S05", partial(same_schema, S05, s05)),
        (
            "S06",
            partial(
                same_schema,
                {
                    "$fields": {
                        "a": "list[str]",
                        "b": ["int"],
                        "c": "list",
                        "d": "list[list[float]]",
                        "e": {"type": "list", "items": "str", "min_length": 1, "max_length": 5},
                        "f": "list[int?]",
                    }
                },
                s06,
            ),
        ),
        (
            "S07",
            partial(
                same_schema,
                {
                    "$fields": {
                        "a": "dict",
                        "b": "dict[int]",
                        "c": "dict[str, float]",
                        "d": {"type": "dict", "values": "str", "max_length": 10},
                    }
                },
                s07,
            ),
        ),
        (
            "S08",
            partial(
                same_schema,
                {
                    "$fields": {
                        "urgencia": {"type": "literal", "choices": ["baixa", "media", "alta"]},
                        "nivel": {"type": "literal?", "choices": [1, 2, 3]},
                    }
                },
                s08,
            ),
        ),
        (
            "S09",
            partial(
                same_schema,
                {
                    "$fields": {
                        "cor": {"type": "enum", "name": "Cor", "choices": ["verde", "azul claro"]},
                        "prioridade": {"type": "enum", "choices": [1, 2]},
                    }
                },
                s09,
            ),
        ),
        ("S10", partial(same_schema, S10, s10)),
        (
            "S11",
            partial(
                same_schema,
                {
                    "$fields": {
                        "sigla": {"type": "str", "min_length": 2, "max_length": 3, "pattern": "^[A-Z]+$"},
                        "contato": {"type": "email?", "max_length": 80},
                    }
                },
                s11,
            ),
        ),
        (
            "S12",
            partial(
                same_schema,
                {
                    "$fields": {
                        "pagina": {"type": "int", "default": 1, "ge": 1},
                        "ordem": {"type": "str?", "default": "asc"},
                        "tags": {"type": "list[str]", "default": []},
                        "inicio": {"type": "date", "default": "2024-01-01"},
                        "cidade": {"type": "str", "examples": ["Recife", "Natal"]},
                    }
                },
                s12,
            ),
        ),
        ("S13", partial(same_schema, {"$fields": {"cliente": {"nome": "str", "email": "email?"}}}, s13)),
        (
            "S14",
            partial(
                same_schema,
                {
                    "$fields": {
                        "entrega": {
                            "type": "object?",
                            "name": "Endereco",
                            "doc": "Endereço de entrega.",
                            "description": "Onde entregar",
                            "config": {"extra": "forbid"},
                            "fields": {"rua": "str", "type": "str"},
                        }
                    }
                },
                s14,
            ),
        ),
        ("S15", partial(same_schema, {"$fields": {"itens": [{"sku": "str", "qtd": {"type": "int", "ge": 1}}]}}, s15)),
        (
            "S16",
            partial(
                same_schema,
                {"$fields": {"destino": {"type": "union", "variants": [{"rua": "str"}, {"cep": "str"}, "null"]}}},
                s16,
            ),
        ),
        ("S17", partial(same_schema, S17, s17)),
        ("S18", partial(same_schema, {"idade": "int"}, s18, mode="spec")),
        ("S19", partial(same_schema, {"$name": "A", "$fields": {"x": "int"}}, s19, name="B")),
        (
            "S20",
            partial(
                same_schema, {"$fields": {"codigos": {"type": "list", "items": {"type": "str", "max_length": 4}}}}, s20
            ),
        ),
        ("S21", partial(same_schema, {"$fields": {"mapa": {"type": "dict", "values": {"x": "int"}}}}, s21)),
        ("X01", partial(raises, ii, json_to_model, 42)),
        ("X02", partial(raises, ii, json_to_model, "   ")),
        ("X03", partial(raises, ii, json_to_model, '{"a": 1,}')),
        ("X04", partial(raises, ii, json_to_model, '{"a": 1, "a": 2}')),
        ("X05", partial(raises, ii, json_to_model, '[{"a": 1}]')),
        ("X06", partial(raises, ii, json_to_model, {})),
        ("X07", partial(raises, ii, json_to_model, {"$fields": {}})),
        ("X08", x08),
        ("X09", partial(raises, ii, json_to_model, cycle())),
        ("X10", partial(raises, ii, json_to_model, {"a": {1, 2}})),
        ("X11", partial(raises, ii, json_to_model, {1: "x"})),
        ("X12", partial(raises, ci, json_to_model, {"a": 1}, mode="xml")),
        ("X13", partial(raises, ci, JsonModelBuilder, max_depth=0)),
        ("X14", x14),
        ("X15", partial(raises, ci, json_to_model, {"type": "object", "properties": {"a": {"type": "integer"}}})),
        ("X16", partial(raises, ci, json_to_model, {"$fields": {"a": "inteiro"}})),
        ("X17", partial(raises, ci, json_to_model, {"$fields": {"a": "list[int"}})),
        ("X18", partial(raises, ci, json_to_model, {"$fields": {"a": "dict[int, str]"}})),
        ("X19", partial(raises, ci, json_to_model, {"$fields": {"a": {"type": "int", "min_length": 1}}})),
        ("X20", partial(raises, ci, json_to_model, {"$fields": {"a": {"type": "int | str", "ge": 1}}})),
        ("X21", partial(raises, ci, json_to_model, {"$fields": {"a": {"type": "str", "pattern": "("}}})),
        ("X22", partial(raises, ci, json_to_model, {"$fields": {"a": {"type": "str", "pattern": "(?<=a)b"}}})),
        ("X23", partial(raises, ci, json_to_model, {"$fields": {"a": {"type": "int", "ge": 10, "le": 1}}})),
        ("X24", partial(raises, ci, json_to_model, {"$fields": {"a": {"type": "int", "default": "x"}}})),
        ("X25", partial(raises, ci, json_to_model, {"$fields": {"a": {"type": "int", "minimo": 1}}})),
        ("X26", partial(raises, ci, json_to_model, {"$fields": {"a": {"type": "literal", "choices": []}}})),
        ("X27", partial(raises, ci, json_to_model, {"$fields": {"a": {"type": "enum", "choices": ["x", 1]}}})),
        ("X28", partial(raises, ci, json_to_model, {"$fields": {"a": {"type": "union", "variants": ["int"]}}})),
        ("X29", partial(raises, ci, json_to_model, {"$fields": {"a": {"type": "object"}}})),
        ("X30", partial(raises, ci, json_to_model, {"$fields": {"a": {}}})),
        ("X31", partial(raises, ci, json_to_model, {"$fields": {"a": ["int", "str"]}})),
        ("X32", partial(raises, ci, json_to_model, {"$fields": {"a": 5}})),
        ("X33", partial(raises, ci, json_to_model, {"$fields": {"a": "int"}, "extra": 1})),
        ("X34", partial(raises, ci, json_to_model, {"$name": "X", "a": "int"}, mode="spec")),
        (
            "X35",
            partial(
                raises,
                ci,
                json_to_model,
                {"$fields": {"a": {"type": "list", "items": {"type": "int", "description": "x"}}}},
            ),
        ),
        (
            "X36",
            partial(
                raises,
                ci,
                json_to_model,
                {
                    "$fields": {
                        "a": {"type": "object", "name": "X", "fields": {"b": "int"}},
                        "c": {"type": "enum", "name": "X", "choices": ["y"]},
                    }
                },
            ),
        ),
        ("X37", partial(raises, ci, json_to_model, {"$config": {"extra": "talvez"}, "$fields": {"a": "int"}})),
        ("X38", partial(raises, ci, json_to_model, {"$fields": {"a": {"type": "date", "ge": "2024-01-01"}}})),
        ("X39", partial(raises, ci, json_to_model, {"a": 1}, description=5)),
        ("B01", b01),
        ("B02", b02),
        ("B03", b03),
        ("B04", b04),
        ("B05", b05),
        ("C1", partial(same_schema, C1, c1, name="Pedido")),
        ("C2", partial(same_schema, C2, c2, name="Produto")),
        ("C3", partial(same_schema, C3, c3)),
    ]


@guarded()
def run_case(ident: str, check: Callable[[], bool]) -> bool:
    """Roda check e mostra se o caso ident passou."""
    detail = ""
    try:
        passed = bool(check())
    except Exception as error:
        passed, detail = False, f" ({type(error).__name__}: {error})"
    print(f"[{'PASSOU' if passed else 'FALHOU'}] {ident}{detail}", flush=True)
    return passed


@guarded()
def main() -> int:
    """Roda todos os casos e devolve 0 se todos passarem."""
    sys.stdout.reconfigure(encoding="utf-8")
    logging.disable(logging.CRITICAL)
    cases = all_cases()
    passed = sum(run_case(ident, check) for ident, check in cases)
    print(f"\n{passed} de {len(cases)} casos passaram", flush=True)
    if passed != len(cases):
        return 1
    print("json_to_model_cases: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
