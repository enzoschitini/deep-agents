"""Regras do texto de entrada.

Como testar, na raiz do repositório (sem API):
    uv run python prototypes/parsers/input_validator.py

Confere: texto válido passa; vazio, em branco e grande demais são rejeitados.
Esperado na última linha: "input_validator: ok". As mensagens de erro antes dela são provocadas pelo teste.
"""

from prototypes.parsers.errors import ConfigurationError, InvalidInputError, guarded


class InputValidator:
    """Decide se um texto pode ser enviado ao modelo.

    Parâmetros:
        max_chars: tamanho máximo aceito, em caracteres.
    """

    @guarded(ConfigurationError)
    def __init__(self, max_chars: int) -> None:
        """Guarda max_chars, que deve ser positivo."""
        if max_chars < 1:
            raise ConfigurationError("max_chars deve ser positivo")
        self._max_chars = max_chars

    @guarded(InvalidInputError)
    def validate(self, text: str) -> str:
        """Devolve text se for válido; senão levanta InvalidInputError."""
        if not isinstance(text, str) or not text.strip():
            raise InvalidInputError("o texto está vazio ou não é uma string")
        if len(text) > self._max_chars:
            raise InvalidInputError(f"o texto passa de {self._max_chars} caracteres")
        return text


if __name__ == "__main__":
    validator = InputValidator(max_chars=10)
    assert validator.validate(" ok ") == " ok "
    for invalid in (None, "   ", "x" * 11):
        try:
            validator.validate(invalid)
        except InvalidInputError:
            continue
        raise AssertionError(f"{invalid!r} deveria ser rejeitado")
    print("input_validator: ok")
