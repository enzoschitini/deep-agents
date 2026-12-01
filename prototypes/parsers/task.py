"""Descrição de uma extração: schema e prompts.

Como testar, na raiz do repositório (sem API):
    uv run python prototypes/parsers/task.py

Confere: o texto entra no lugar de {text}; template sem {text} é rejeitado.
Esperado na última linha: "task: ok". As mensagens de erro antes dela são provocadas pelo teste.
"""

from dataclasses import dataclass

from pydantic import BaseModel

from prototypes.parsers.errors import ConfigurationError, guarded

TEXT_PLACEHOLDER = "{text}"


@dataclass(frozen=True)
class ParsingTask[T: BaseModel]:
    """O que extrair de um texto.

    Parâmetros:
        name: identificador da tarefa, usado nos logs e nas métricas.
        schema: modelo Pydantic que define o JSON de saída.
        system_prompt: instruções de como analisar o texto.
        user_template: mensagem enviada, com {text} no lugar do texto.
    """

    name: str
    schema: type[T]
    system_prompt: str
    user_template: str = TEXT_PLACEHOLDER

    @guarded(ConfigurationError)
    def __post_init__(self) -> None:
        """Confere os campos da tarefa."""
        if not self.name.strip():
            raise ConfigurationError("a tarefa precisa de um nome")
        if not (isinstance(self.schema, type) and issubclass(self.schema, BaseModel)):
            raise ConfigurationError(f"tarefa {self.name}: o schema deve ser uma classe BaseModel")
        if not self.system_prompt.strip():
            raise ConfigurationError(f"tarefa {self.name}: o prompt de sistema está vazio")
        if TEXT_PLACEHOLDER not in self.user_template:
            raise ConfigurationError(f"tarefa {self.name}: o template precisa conter {TEXT_PLACEHOLDER}")

    @guarded(ConfigurationError)
    def render(self, text: str) -> str:
        """Devolve a mensagem do usuário com text no lugar de {text}."""
        return self.user_template.replace(TEXT_PLACEHOLDER, text)


if __name__ == "__main__":

    class Contact(BaseModel):
        """Contato de uma pessoa."""

        name: str

    task = ParsingTask("contact", Contact, "Extraia o contato.", 'Formato {"a": 1}. Texto: {text}')
    assert task.render("Ana {x}") == 'Formato {"a": 1}. Texto: Ana {x}'
    try:
        ParsingTask("contact", Contact, "Extraia o contato.", "sem marcador")
    except ConfigurationError:
        print("task: ok")
    else:
        raise AssertionError("template sem {text} deveria ser rejeitado")
