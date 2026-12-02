"""Perfil do harness válido só durante a criação de um agente.

O registro do deepagents é global por modelo e mescla perfis; aqui a entrada volta ao que era depois da criação.
Usa o registro privado da biblioteca (verificado na 0.7.19).

Teste (sem custo): `uv run --with pytest python -m pytest tests/test_agents.py -k profile`.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator
from contextlib import contextmanager

from deepagents import HarnessProfile, register_harness_profile
from deepagents.profiles.harness import harness_profiles as registry

_LOCK = threading.Lock()

logger = logging.getLogger(__name__)


@contextmanager
def harness_profile_scope(key: str, profile: HarnessProfile) -> Iterator[None]:
    """Registra `profile` para `key` ("provedor:modelo") e restaura a entrada anterior ao sair, mesmo com erro."""
    with _LOCK:
        try:
            registry._ensure_harness_profiles_loaded()
            previous = registry._HARNESS_PROFILES.get(key)
        except AttributeError:
            logger.exception("o registro de perfis do deepagents mudou")
            raise
        try:
            register_harness_profile(key, profile)
            yield
        finally:
            if previous is None:
                registry._HARNESS_PROFILES.pop(key, None)
            else:
                registry._HARNESS_PROFILES[key] = previous
