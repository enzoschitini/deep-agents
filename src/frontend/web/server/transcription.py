"""Transcrição de áudio em texto para `POST /api/transcribe` (ditado do chat).

Teste (sem custo, cliente falso): `uv run python -m src.frontend.web.server.transcription`
Confere o texto devolvido e os erros 400/413/415/502; esperado "transcription: ok".
"""

from __future__ import annotations

import logging
import os

from openai import OpenAI

TRANSCRIPTION_MODEL = "openai:gpt-transcribe"
MAX_AUDIO_BYTES = 10 * 1024 * 1024
PROVIDERS = {
    "openai": (None, "OPENAI_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
}
EXTENSIONS = {
    "audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/x-m4a": "m4a",
    "audio/mpeg": "mp3", "audio/wav": "wav", "audio/x-wav": "wav",
}
TIMEOUT_SECONDS = 60

logger = logging.getLogger(__name__)


class TranscriptionError(Exception):
    """Falha prevista da transcrição. Recebe a mensagem para a tela e o status HTTP."""

    def __init__(self, message: str, status: int) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


class Transcriber:
    """Converte áudio em texto. Recebe o modelo ("provedor:modelo") e, opcionalmente, um cliente pronto."""

    def __init__(self, model: str = TRANSCRIPTION_MODEL, client: object | None = None) -> None:
        self.provider, _, self.model = model.partition(":")
        self.client = client

    def transcribe(self, audio: bytes, content_type: str) -> str:
        """Devolve o texto falado em `audio`; falha prevista vira `TranscriptionError`."""
        extension = self._extension(audio, content_type)
        try:
            result = self._client().audio.transcriptions.create(model=self.model, file=(f"dictation.{extension}", audio))
            return (result.text or "").strip()
        except TranscriptionError:
            raise
        except Exception as error:
            logger.exception("transcription failed with %s:%s", self.provider, self.model)
            raise TranscriptionError("The audio could not be transcribed. Try again.", 502) from error

    def _extension(self, audio: bytes, content_type: str) -> str:
        """Valida o áudio e devolve a extensão que o provedor usa para reconhecer o formato."""
        kind = (content_type or "").split(";")[0].strip().lower()
        if not audio:
            error = TranscriptionError("No audio was received.", 400)
        elif len(audio) > MAX_AUDIO_BYTES:
            error = TranscriptionError("The recording is too long.", 413)
        elif kind not in EXTENSIONS:
            error = TranscriptionError("This audio format is not supported.", 415)
        else:
            return EXTENSIONS[kind]
        logger.warning("audio refused (%s bytes, %r): %s", len(audio), kind, error.message)
        raise error

    def _client(self) -> object:
        """Cria o cliente no primeiro uso, para o servidor subir mesmo sem a chave."""
        if self.client is None:
            try:
                base_url, key_name = PROVIDERS[self.provider]
                self.client = OpenAI(api_key=os.environ[key_name], base_url=base_url, timeout=TIMEOUT_SECONDS)
            except Exception as error:
                logger.exception("transcription is not configured for provider %r", self.provider)
                raise TranscriptionError("Transcription is not configured: check the API key.", 503) from error
        return self.client


if __name__ == "__main__":
    from types import SimpleNamespace

    def fake(create):
        return SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create)))

    def status_of(transcriber: Transcriber, audio: bytes, content_type: str) -> int:
        try:
            transcriber.transcribe(audio, content_type)
        except TranscriptionError as error:
            return error.status
        return 200

    def broken(**_):
        raise RuntimeError("provider down")

    logging.disable(logging.CRITICAL)
    echo = Transcriber(client=fake(lambda **kw: SimpleNamespace(text=f" {kw['file'][0]} ")))
    assert echo.transcribe(b"x", "audio/webm;codecs=opus") == "dictation.webm"
    assert echo.transcribe(b"x", "audio/mp4") == "dictation.m4a"
    assert status_of(echo, b"", "audio/webm") == 400
    assert status_of(echo, b"x" * (MAX_AUDIO_BYTES + 1), "audio/webm") == 413
    assert status_of(echo, b"x", "text/plain") == 415
    assert status_of(Transcriber(client=fake(broken)), b"x", "audio/webm") == 502
    assert status_of(Transcriber("unknown:model"), b"x", "audio/webm") == 503
    print("transcription: ok")
