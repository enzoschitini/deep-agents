"""Servidor HTTP (só biblioteca padrão): serve `frontend/` e a API do agente.

  GET  /api/state          modelo, sessão atual, mensagens e lista de sessões
  POST /api/chat           {"message": "...", "debug"?: bool} -> fluxo SSE (`data: <json>\n\n`), um `StreamEvent.to_dict()` por
                           evento (kind/phase/id/parent_id/label/data...; ver `chat_service.py`): resposta em `response/delta`,
                           atividades (tool/subagent/skill...) em start/end/error, fim em `run/end` (answer, sources, metrics)
                           ou `run/error`; avisos em `notice`. Não há mais os eventos `step` e `answer`.
  GET  /api/agents         catalog of agents: {"default", "agents": [{"id","name","description","model"}]}
  GET  /api/agents/<id>    one agent in detail: summary + system_prompt, tools, skills, subagents, limits (read-only)
  POST /api/agent          {"id": "..."} switches the agent: opens a new, empty chat with it (each agent keeps its own
                           chats); 409 while a reply is running. POST /api/chat may carry "agent_id": a mismatch is a 409
  POST /api/model          {"model": "provider:modello"} cambia il modello (come /modello nella CLI)
  GET  /api/usage?period=7d|30d|all   resumo de uso (do rastreamento)
  GET  /api/images         nomes dos arquivos da pasta `image/` (servidos em /image/<nome>; capas do blog)
  GET  /api/export         baixa todas as conversas em JSON
  GET  /api/applications/<id>/options   o que a tela da aplicação precisa (modelos, padrões)
  POST /api/applications/<id>/run        executa a aplicação: corpo e resposta em `applications/<id>/service.py`;
                                         falha prevista -> {"error": msg} com 400/404/422/502
  GET  /api/applications   catálogo de aplicações: [{"id","name","summary","description"}], na ordem do catálogo
  GET  /api/files/<id>     um anexo (`?download=1` baixa); HTML sai isolado em sandbox, sem rede
  GET  /api/files/<id>/preview  anexo Word convertido em HTML
  POST /api/chat com "instructions": preferências do usuário para o turno
  GET  /api/knowledge/bases               {"bases": [...]} (ver `knowledge.py`)
  POST /api/knowledge/bases               {"name", "description"} cria a base e devolve o id dela
  POST /api/knowledge/bases/<id>/update   {"name", "description"}
  POST /api/knowledge/bases/<id>/delete
  POST /api/knowledge/bases/<id>/files?name=<arquivo>  corpo = bytes do arquivo -> fluxo SSE, um evento por etapa
  POST /api/knowledge/bases/<id>/files/<file_id>/delete
  POST /api/transcribe     corpo = bytes do áudio gravado -> {"text"} (ver `transcription.py`)
  POST /api/chat/stop      interrompe il turno in corso -> {"stopped": bool}
  POST /api/chat com "replace_last": true refaz a última pergunta e resposta
  POST /api/session/star   {"id", "starred"} fixa ou solta uma sessão
  POST /api/session/folder {"ids", "folder"} move sessões para uma pasta (vazio = fora de pasta)
  POST /api/session/rename {"id", "title"} names the session (titolo vuoto = automatico)
  POST /api/session/delete {"id": "..."} e /api/session/delete_all eliminano le sessioni (anche per la CLI)
  POST /api/session/new    começa uma sessão vazia
  POST /api/session/resume {"id": "..."} retoma uma sessão salva

Escuta só em 127.0.0.1: o agente gasta crédito de API e tem acesso à pasta do pacote."""

from __future__ import annotations

import json
import logging
import sys
import time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

from src.harness.attachments.docx import docx_to_html
from src.applications.base import ApplicationError
from src.embedding.errors import EmbeddingError
from src.frontend.web.server.agents import get_agent, list_agents
from src.frontend.web.server.applications import application_options, list_applications, run_application
from src.frontend.web.server.chat_service import ChatService
from src.frontend.web.server.transcription import MAX_AUDIO_BYTES, Transcriber, TranscriptionError
from src.frontend.web.server import knowledge

FRONTEND_DIR = Path(__file__).resolve().parents[1] / "chat"
IMAGE_DIR = Path(__file__).resolve().parents[4] / "image"
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif")
MAX_BODY = 64 * 1024
MAX_APP_BODY = 1024 * 1024
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
)

SCRIPT_HOSTS = "https://cdn.jsdelivr.net https://cdnjs.cloudflare.com https://unpkg.com https://cdn.plot.ly https://d3js.org"
HTML_FILE_POLICY = (
    f"sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' {SCRIPT_HOSTS}; "
    f"style-src 'unsafe-inline' https://fonts.googleapis.com {SCRIPT_HOSTS}; "
    f"font-src data: https://fonts.gstatic.com {SCRIPT_HOSTS}; img-src data: blob:; connect-src 'none'; "
    "form-action 'none'; base-uri 'none'; frame-ancestors 'self'"
)
PDF_FILE_POLICY = "frame-ancestors 'self'"
PLAIN_FILE_POLICY = "default-src 'none'; frame-ancestors 'self'"
FILE_TYPES = {
    "html": ("text/html; charset=utf-8", HTML_FILE_POLICY),
    "text": ("text/plain; charset=utf-8", PLAIN_FILE_POLICY),
    "csv": ("text/plain; charset=utf-8", PLAIN_FILE_POLICY),
    "pdf": ("application/pdf", PDF_FILE_POLICY),
    "word": ("application/octet-stream", PLAIN_FILE_POLICY),
}

logger = logging.getLogger(__name__)


class Handler(SimpleHTTPRequestHandler):
    service: ChatService   # definido em `make_server`
    transcriber = Transcriber()
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript", ".css": "text/css", ".woff2": "font/woff2", ".svg": "image/svg+xml",
    }

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, directory=str(FRONTEND_DIR), **kwargs)

    def translate_path(self, path: str) -> str:
        """`/image/<arquivo>` vem da pasta `image/` da raiz do repo (só imagens, sem subpastas); o resto, do front."""
        route = unquote(urlsplit(path).path)
        if route.startswith("/image/"):
            name = route.removeprefix("/image/")
            if name and "/" not in name and "\\" not in name and not name.startswith(".") and name.lower().endswith(IMAGE_SUFFIXES):
                return str(IMAGE_DIR / name)
            return str(FRONTEND_DIR / "__not_found__")
        return super().translate_path(path)

    policy = CONTENT_SECURITY_POLICY

    _started: float | None = 0.0   # início do pedido; None = resposta em fluxo, sem duração a informar

    def parse_request(self) -> bool:
        """Cada pedido começa com a política da página e o relógio zerado."""
        self.policy = CONTENT_SECURITY_POLICY
        self._started = time.perf_counter()
        return super().parse_request()

    def log_request(self, code="-", size="-") -> None:
        """Uma linha por pedido: API em INFO, arquivos da página em DEBUG, 4xx em WARNING e 5xx em ERROR."""
        target = getattr(self, "path", "")   # ausente se o pedido nem chegou a ser lido
        try:
            status = int(code)
        except (TypeError, ValueError):
            status = 0
        if status >= 500:
            level = logging.ERROR
        elif status >= 400:
            level = logging.WARNING
        else:
            level = logging.INFO if target.startswith("/api/") else logging.DEBUG
        took = f" ({(time.perf_counter() - self._started) * 1000:.0f} ms)" if self._started is not None else ""
        logger.log(level, "%s %s → %s%s", self.command or "?", target or "?", code, took)

    def log_message(self, format, *args) -> None:
        """Erros do próprio protocolo HTTP (pedido malformado, tempo esgotado): WARNING.
        O "code 404, message ..." do `send_error` é ignorado: o `log_request` seguinte já registra o status."""
        if format.startswith("code "):
            return
        logger.warning("http: %s", format % args)

    def end_headers(self) -> None:
        """Acrescenta a política de conteúdo a toda resposta e faz o navegador revalidar os arquivos da página."""
        try:
            self.send_header("Content-Security-Policy", self.policy)
            if not self.path.startswith("/api/"):
                self.send_header("Cache-Control", "no-cache")
        except Exception:
            logger.exception("failed to build the response headers")
        super().end_headers()

    # ------------------------------------------------------------------ helpers
    def _json(self, payload, status: int = 200, filename: str | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def _body(self, limit: int = MAX_BODY) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length > limit:
            return {}
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def _same_origin(self) -> bool:
        """Bloqueia POSTs vindos de outras páginas abertas no navegador (CSRF): o agente tem custo e acesso a arquivos."""
        origin = self.headers.get("Origin")
        host = self.headers.get("Host")
        return origin is None or origin in (f"http://{host}", f"https://{host}")

    # ------------------------------------------------------------------- rotas
    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path == "/api/state":
            return self._json(self.service.state())
        if url.path == "/api/usage":
            return self._usage(parse_qs(url.query).get("period", ["7d"])[0])
        if url.path == "/api/export":
            return self._export()
        if url.path == "/api/applications":
            return self._applications()
        if url.path == "/api/agents":
            return self._agents(list_agents)
        if url.path == "/api/images":
            return self._images()
        if url.path == "/api/knowledge/bases":
            return self._knowledge_call(knowledge.list_bases)
        parts = url.path.strip("/").split("/")
        if len(parts) == 3 and parts[:2] == ["api", "agents"]:
            return self._agents(lambda: get_agent(parts[2]))
        if len(parts) == 4 and parts[:2] == ["api", "applications"] and parts[3] == "options":
            return self._application_call(lambda: application_options(parts[2]))
        if url.path.startswith("/api/files/"):
            return self._file(url.path.removeprefix("/api/files/"), "download" in parse_qs(url.query))
        super().do_GET()

    def _file(self, route: str, download: bool) -> None:
        """Entrega um anexo (ou a pré-visualização dele); só o que está registrado, nunca um caminho."""
        try:
            file_id, _, action = route.partition("/")
            store = self.service.attachments
            found = store.get(file_id) if store is not None else None
            if found is None or action not in ("", "preview"):
                return self._json({"error": "file not found"}, HTTPStatus.NOT_FOUND)
            meta, body = found
            if action == "preview":
                return self._preview(meta, body)
            content_type, policy = FILE_TYPES[meta["kind"]]
            attach = download or meta["kind"] == "word"
            self.policy = policy
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Disposition",
                             f"{'attachment' if attach else 'inline'}; filename*=UTF-8''{quote(meta['name'])}")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionError):
            logger.info("the browser closed the connection while receiving the attachment")
        except Exception:
            logger.exception("failed to send the attachment")
            self._json({"error": "file unavailable"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _preview(self, meta: dict, body: bytes) -> None:
        """HTML de um anexo Word; outros formatos não têm pré-visualização convertida."""
        if meta["kind"] != "word":
            return self._json({"error": "preview unavailable"}, HTTPStatus.NOT_FOUND)
        try:
            self._json({"html": docx_to_html(body)})
        except ValueError as e:
            self._json({"error": str(e)}, HTTPStatus.UNPROCESSABLE_ENTITY)

    def _usage(self, period: str) -> None:
        """Responde o resumo de uso; período desconhecido é 400."""
        try:
            self._json(self.service.usage(period))
        except ValueError as e:
            self._json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
        except Exception:
            logger.exception("failed to answer the usage summary")
            self._json({"error": "summary unavailable"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _agents(self, build) -> None:
        """Responde o catálogo de agentes (ou o detalhe de um); id desconhecido é 404."""
        try:
            payload = build()
        except Exception:
            logger.exception("failed to build the agent catalog")
            return self._json({"error": "agents unavailable"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        if payload is None:
            return self._json({"error": "agent not found"}, HTTPStatus.NOT_FOUND)
        self._json(payload)

    def _applications(self) -> None:
        """Responde o catálogo de aplicações."""
        try:
            self._json(list_applications())
        except Exception:
            logger.exception("failed to list the applications")
            self._json({"error": "applications unavailable"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _application_call(self, call) -> None:
        """Roda uma chamada de aplicação e responde o JSON; falha prevista vira {"error"} com o status dela."""
        try:
            result = call()
        except ApplicationError as e:
            cause = f" | cause: {type(e.__cause__).__name__}: {e.__cause__}" if e.__cause__ else ""
            logger.warning("%s → %s %s%s", self.path, e.status, e.message, cause)
            return self._json({"error": e.message}, e.status)
        except Exception:
            logger.exception("%s → unexpected application error", self.path)
            return self._json({"error": "unexpected application error"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        self._json(result)

    def _knowledge_call(self, call) -> None:
        """Responde uma operação das bases de conhecimento; falha prevista vira {"error"} com o status dela."""
        try:
            result = call()
        except EmbeddingError as e:
            return self._json({"error": e.message}, e.status)
        except Exception:
            logger.exception("%s → unexpected knowledge error", self.path)
            return self._json({"error": "unexpected knowledge base error"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        self._json(result)

    def _knowledge_upload(self, base_id: str) -> None:
        """Recebe os bytes de um arquivo e devolve em SSE o andamento da indexação."""
        try:
            name = parse_qs(urlsplit(self.path).query).get("name", [""])[0]
            length = int(self.headers.get("Content-Length") or 0)
            events = knowledge.upload(base_id, name, length, self.rfile)
        except EmbeddingError as e:
            return self._json({"error": e.message}, e.status)
        except Exception:
            logger.exception("%s → failed to receive the file", self.path)
            return self._json({"error": "upload failed"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        self._stream(events, "the file will still be indexed")

    def _transcribe(self) -> None:
        """Recebe o áudio gravado e responde {"text"}; falha prevista vira {"error"} com o status dela."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_AUDIO_BYTES:
                logger.warning("audio refused: %s bytes", length)
                self.close_connection = True
                return self._json({"error": "The recording is too long."}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            audio = self.rfile.read(max(length, 0))
            text = self.transcriber.transcribe(audio, self.headers.get("Content-Type", ""))
        except TranscriptionError as e:
            return self._json({"error": e.message}, e.status)
        except Exception:
            logger.exception("%s → failed to receive the audio", self.path)
            return self._json({"error": "transcription failed"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        self._json({"text": text})

    def _stream(self, events, on_close: str) -> None:
        """Envia `events` em SSE; se o navegador fechar, o trabalho continua até o fim."""
        self._started = None
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.send_header("X-Accel-Buffering", "no")   # proxies (nginx) não podem acumular o SSE
            self.end_headers()
            for event in events:
                self.wfile.write(f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode())
                self.wfile.flush()
        except (BrokenPipeError, ConnectionError):
            logger.info("the browser closed the stream: %s", on_close)
            for _ in events:   # esgota a fila: o trabalho em curso não pode ficar pela metade
                pass
        self.close_connection = True

    def _images(self) -> None:
        """Lista as imagens da pasta `image/` (o blog escolhe capas entre elas); pasta ausente = lista vazia."""
        try:
            names = sorted(f.name for f in IMAGE_DIR.iterdir()
                           if f.is_file() and f.suffix.lower() in IMAGE_SUFFIXES and not f.name.startswith((".", "profile"))) if IMAGE_DIR.is_dir() else []
            self._json({"images": names})
        except Exception:
            logger.exception("failed to list the images")
            self._json({"error": "images unavailable"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _export(self) -> None:
        """Envia as conversas como arquivo para baixar."""
        try:
            self._json(self.service.export(), filename="alighiero-chat.json")
        except Exception:
            logger.exception("failed to export")
            self._json({"error": "export failed"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:
        if not self._same_origin():
            logger.warning("blocked a POST to %s from another origin: %s", self.path, self.headers.get("Origin"))
            return self._json({"error": "origin not allowed"}, HTTPStatus.FORBIDDEN)
        route = self.path.split("?")[0]
        if route == "/api/transcribe":
            return self._transcribe()
        parts = route.strip("/").split("/")
        if len(parts) == 4 and parts[:2] == ["api", "applications"] and parts[3] == "run":
            payload = self._body(MAX_APP_BODY)
            return self._application_call(lambda: run_application(parts[2], payload))
        if parts[:3] == ["api", "knowledge", "bases"] and len(parts) == 5 and parts[4] == "files":
            return self._knowledge_upload(parts[3])
        body = self._body()
        if parts[:3] == ["api", "knowledge", "bases"]:
            return self._knowledge_call(lambda: knowledge.change(parts[3:], body))
        if route == "/api/agent":
            error = self.service.set_agent(str(body.get("id", "")))
            return self._json(self.service.state() if error is None else {"error": error}, 200 if error is None else HTTPStatus.CONFLICT)
        if route == "/api/chat":
            agent_id = str(body.get("agent_id") or "")
            if agent_id and agent_id != self.service.state_agent():
                return self._json({"error": "the agent changed in another tab: reload the page"}, HTTPStatus.CONFLICT)
            try:
                scope = knowledge.turn_scope(body.get("knowledge_base_ids"))
            except EmbeddingError as e:
                return self._json({"error": e.message}, e.status)
            return self._chat(str(body.get("message", "")).strip(), debug=bool(body.get("debug")), scope=scope,
                              replace_last=bool(body.get("replace_last")),
                              instructions=str(body.get("instructions") or ""))
        if route == "/api/chat/stop":
            return self._json({"stopped": self.service.stop()})
        if route == "/api/session/star":
            ok = self.service.star_session(str(body.get("id", "")), bool(body.get("starred")))
            return self._json(self.service.state() if ok else {"error": "session not found"}, 200 if ok else HTTPStatus.NOT_FOUND)
        if route == "/api/session/folder":
            ids = body.get("ids")
            ok = isinstance(ids, list) and self.service.set_folder([str(i) for i in ids], str(body.get("folder", "")))
            return self._json(self.service.state() if ok else {"error": "session not found"}, 200 if ok else HTTPStatus.NOT_FOUND)
        if route == "/api/model":
            error = self.service.set_model(str(body.get("model", "")))
            return self._json(self.service.state() if error is None else {"error": error}, 200 if error is None else HTTPStatus.CONFLICT)
        if route == "/api/session/rename":
            ok = self.service.rename_session(str(body.get("id", "")), str(body.get("title", "")))
            return self._json(self.service.state() if ok else {"error": "session not found"}, 200 if ok else HTTPStatus.NOT_FOUND)
        if route == "/api/session/delete":
            ok = self.service.delete_session(str(body.get("id", "")))
            return self._json(self.service.state() if ok else {"error": "session not found or a response is in progress"}, 200 if ok else HTTPStatus.CONFLICT)
        if route == "/api/session/delete_all":
            ok = self.service.delete_all_sessions()
            return self._json(self.service.state() if ok else {"error": "a response is in progress"}, 200 if ok else HTTPStatus.CONFLICT)
        if route == "/api/session/new":
            ok = self.service.new_session()
            return self._json(self.service.state() if ok else {"error": "a response is in progress"}, 200 if ok else HTTPStatus.CONFLICT)
        if route == "/api/session/resume":
            ok = self.service.resume(str(body.get("id", "")))
            return self._json(self.service.state() if ok else {"error": "session not found or a response is in progress"}, 200 if ok else HTTPStatus.CONFLICT)
        self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def _chat(self, message: str, debug: bool = False, replace_last: bool = False, instructions: str = "",
              scope: dict | None = None) -> None:
        if not message:
            return self._json({"error": "empty message"}, HTTPStatus.BAD_REQUEST)
        if replace_last and not self.service.can_replace():
            return self._json({"error": "no response to regenerate"}, HTTPStatus.CONFLICT)
        events = self.service.send(message, debug=debug, replace_last=replace_last, instructions=instructions,
                                   scope=scope)
        if events is None:
            return self._json({"error": "a response is already in progress"}, HTTPStatus.CONFLICT)
        self._stream(events, "the turn will finish and be saved anyway")


def make_server(service: ChatService, host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"service": service})
    server = _Server((host, port), handler)
    server.daemon_threads = True
    return server


class _Server(ThreadingHTTPServer):
    # No Windows, SO_REUSEADDR deixa DOIS processos escutarem a mesma porta (um deles responde às cegas):
    # desligado, uma segunda instância falha na hora com "porta já em uso".
    allow_reuse_address = False

    def handle_error(self, request, client_address) -> None:
        """Erro ao atender uma conexão, pelos logs (o padrão imprime o traceback cru no terminal).
        O navegador cortar a conexão é rotina e fica em DEBUG; o resto é ERROR, com a caixa de detalhes."""
        error = sys.exc_info()[1]
        if isinstance(error, (ConnectionError, TimeoutError)):
            logger.debug("connection from %s dropped: %s", client_address[0], type(error).__name__)
            return
        logger.exception("unhandled error serving %s", client_address[0])
