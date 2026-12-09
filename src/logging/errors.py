"""Erro de configuração do módulo de logs.

Como testar, na raiz do repositório (sem custo, sem rede):
    uv run python src/logging/errors.py

Confere: o erro é um ValueError e guarda a mensagem.
Esperado: "errors: ok".
"""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


class LoggingSetupError(ValueError):
    """Nível ou cor inválidos no código. Parâmetros: a mensagem com os valores aceitos."""


if __name__ == "__main__":
    error = LoggingSetupError("invalid log level: 'TUDO'")
    assert isinstance(error, ValueError)
    assert "TUDO" in str(error)
    print("errors: ok")
