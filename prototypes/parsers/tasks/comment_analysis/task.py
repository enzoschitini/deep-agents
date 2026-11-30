"""Tarefa de análise de comentários: prompts ligados ao schema AnaliseComentario.

Como testar, na raiz do repositório (sem API):
    uv run python prototypes/parsers/tasks/comment_analysis/task.py

Confere: a mensagem enviada e o schema ligado à tarefa.
Esperado na última linha: "comment_analysis.task: ok".
"""

from prototypes.parsers.task import ParsingTask
from prototypes.parsers.tasks.comment_analysis.schema import AnaliseComentario

SYSTEM_PROMPT = """\
Você é um analista de feedback de clientes.
Recebe um texto (comentário, review, mensagem) e o analisa.
Regras:
- Não invente informação que não está no texto.
- Liste cada ponto levantado separadamente, com o trecho que o comprova.
- Use "misto" quando houver pontos positivos e negativos relevantes.
- Responda os campos de texto no mesmo idioma do comentário.
"""

COMMENT_ANALYSIS = ParsingTask(
    name="comment_analysis",
    schema=AnaliseComentario,
    system_prompt=SYSTEM_PROMPT,
    user_template="Analise este comentário:\n\n{text}",
)


if __name__ == "__main__":
    assert COMMENT_ANALYSIS.render("ótimo") == "Analise este comentário:\n\nótimo"
    assert COMMENT_ANALYSIS.schema is AnaliseComentario
    print("comment_analysis.task: ok")
