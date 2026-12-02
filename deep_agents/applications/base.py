"""Contrato que cada aplicação cumpre para ser executada pela API web.

Uma aplicação expõe um objeto com `options()` (o que a tela precisa para montar o formulário) e
`run(payload)` (executa e devolve um dict JSON); falhas que o usuário deve ver viram `ApplicationError`.
O servidor só conhece este contrato: o registro `RUNNERS` fica em `frontend/web/server/applications.py`.

Teste (sem custo): `uv run python deep_agents/applications/base.py`; esperado "base: ok".
"""

from typing import Protocol


class ApplicationError(Exception):
    """Falha de uma execução, com a mensagem para o usuário e o status HTTP correspondente.

    Parâmetros:
        message: texto mostrado na tela.
        status: 400 entrada ou configuração inválida; 422 o modelo não entregou; 502 falha do provedor.
    """

    def __init__(self, message: str, status: int = 400) -> None:
        """Guarda a mensagem e o status."""
        super().__init__(message)
        self.message = message
        self.status = status


class ApplicationRunner(Protocol):
    """O que o servidor espera de uma aplicação."""

    def options(self) -> dict:
        """Dados para a tela montar o formulário (modelos, padrões...)."""

    def run(self, payload: dict) -> dict:
        """Executa a aplicação com o que a tela enviou; levanta ApplicationError em falha previsível."""


if __name__ == "__main__":
    error = ApplicationError("falhou", 422)
    assert (error.message, error.status) == ("falhou", 422)
    print("base: ok")
