"""Tarefa de análise de comentários: prompt de sistema e schema do JSON.

Como testar, na raiz do repositório (sem API):
    uv run python deep_agents/applications/parser/tasks/comment_analysis.py

Confere: o schema aceita um ponto válido e gera o JSON Schema.
Esperado na última linha: "comment_analysis: ok".
"""

from typing import Literal
from pydantic import BaseModel, Field

SYSTEM_PROMPT = """Você é um analista de feedback de clientes.
Recebe um texto (comentário, review, mensagem) e o analisa.
Regras:
- Não invente informação que não está no texto.
- Liste cada ponto levantado separadamente, com o trecho que o comprova.
- Use "misto" quando houver pontos positivos e negativos relevantes.
- Responda os campos de texto no mesmo idioma do comentário.
"""

Polaridade = Literal["positivo", "negativo", "neutro"]


class PontoLevantado(BaseModel):
    """Um ponto específico que a pessoa mencionou no texto."""

    ponto: str = Field(description="O ponto em poucas palavras, ex.: 'entrega atrasada'")
    aspecto: str = Field(
        description="Categoria do ponto, ex.: preço, entrega, atendimento, qualidade, usabilidade"
    )
    sentimento: Polaridade = Field(description="Sentimento da pessoa sobre ESTE ponto")
    trecho: str = Field(description="Trecho do texto original que sustenta o ponto")


class AnaliseComentario(BaseModel):
    """Análise estruturada de um comentário ou texto de opinião."""

    sentimento_geral: Literal["positivo", "negativo", "neutro", "misto"] = Field(
        description="Sentimento predominante do texto inteiro"
    )
    score_sentimento: float = Field(
        ge=-1, le=1, description="De -1 (muito negativo) a 1 (muito positivo)"
    )
    confianca: float = Field(ge=0, le=1, description="Confiança da classificação, de 0 a 1")
    emocoes: list[str] = Field(
        description="Emoções percebidas, ex.: alegria, frustração, raiva, surpresa"
    )
    intencao: Literal["elogio", "reclamacao", "duvida", "sugestao", "relato", "outro"] = Field(
        description="O que a pessoa quer com o comentário"
    )
    pontos_levantados: list[PontoLevantado] = Field(
        description="Todos os pontos que a pessoa levantou, um por item"
    )
    urgencia: Literal["baixa", "media", "alta"] = Field(
        description="Quão urgente é responder ou agir"
    )
    risco_churn: bool = Field(
        description="True se a pessoa ameaça cancelar, trocar de empresa ou não comprar de novo"
    )
    precisa_resposta: bool = Field(description="True se o comentário pede uma resposta da empresa")
    idioma: str = Field(description="Código do idioma do texto, ex.: pt, en, es, it")
    resumo: str = Field(description="Resumo do comentário em uma frase")
    sugestao_resposta: str | None = Field(
        default=None,
        description="Sugestão curta de resposta à pessoa, ou null se não precisar de resposta",
    )


if __name__ == "__main__":
    ponto = PontoLevantado(ponto="atraso", aspecto="entrega", sentimento="negativo", trecho="atrasou")
    assert ponto.sentimento == "negativo"
    assert AnaliseComentario.model_json_schema()["title"] == "AnaliseComentario"
    print("comment_analysis: ok")
