"""ChatService: o que a CLI faz em `ChatCLI._send`, sem terminal. Uma conversa por vez (como a CLI).

Roda o turno numa thread (`AgentStreamer`) e devolve, por uma fila, os eventos do streaming já como dicts
(`StreamEvent.to_dict()`), para o servidor transmiti-los ao navegador em SSE:
  {"kind": "response", "phase": "delta"|"end", "data": {"text", ...}, ...}   texto da resposta (palavra a palavra)
  {"kind": "tool"|"subagent"|"subagent_dynamic"|"skill"|"todos"|"file"|..., "phase": "start"|"end"|"error", "id", "parent_id", "label", ...}
  {"kind": "run", "phase": "end", "data": {"answer", "sources": [...], "documents": [...], "metrics": str, "stats": {...}}}
  {"kind": "run", "phase": "error", "error": "..."}      erro do turno (montado aqui)
  {"kind": "notice", "phase": "info", "data": {"message"}}   aviso não fatal (ex.: falha ao gravar a sessão)
Não existem mais os eventos `step` e `answer`. O fim do fluxo é o `None` na fila."""

from __future__ import annotations

import logging
import queue
import threading
import time
from datetime import datetime
from typing import Any, Callable, Iterator

from src.agents.catalog import load_agent
from src.frontend.web.server.audit import TurnAudit
from src.frontend.web.server.usage import UsageReport
from src.harness.model.catalog import AVAILABLE_MODELS, resolve_choice
from src.harness.model.metrics import format_metrics
from src.harness.prompts.user_instructions import CONFIG_KEY
from src.harness.results import manage_result_json
from src.harness.runtime import AgentRuntime
from src.storage.base import StorageError
from src.harness.streaming.events import EventKind, Phase, Visibility
from src.harness.streaming.streamer import AgentStreamer


logger = logging.getLogger(__name__)

STOP_WAIT_SECONDS = 10
MAX_INSTRUCTIONS = 4000
WRITE_OPS = {"write_file", "edit_file"}
ATTACH_TOOL = "attach_file"
CLOCK_SLACK_SECONDS = 2


def _clip(text: Any, n: int = 110) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: n - 1] + "…"


def _own_event(kind: EventKind, phase: Phase, *, error: str | None = None, data: dict | None = None) -> dict[str, Any]:
    """Evento montado pelo próprio serviço (erro do turno, avisos), no mesmo formato de `StreamEvent.to_dict()`."""
    return {"kind": str(kind), "phase": str(phase), "id": "service", "agent": "main", "error": error,
            "visibility": "primary", "data": data or {}}


class ChatService:
    def __init__(self, backend: AgentRuntime, start_runtime: Callable[[Any], AgentRuntime] = AgentRuntime.start) -> None:
        self.backend = backend
        self._start_runtime = start_runtime
        self._runtimes: dict[str, AgentRuntime] = {}   # agentes já subidos (trocar de volta não recria nada)
        agent_id = getattr(backend.spec, "id", "")
        if agent_id:
            self._runtimes[agent_id] = backend
        self.messages: list[dict[str, str]] = backend.memory.history()   # vazio numa sessão nova
        self._busy = threading.Lock()
        self._stop = threading.Event()
        self._handle: Any = None
        self._usage: UsageReport | None = None
        self._audit = TurnAudit()
        self.attachments = getattr(backend, "attachments", None)
        self.document_sources = getattr(backend, "document_sources", None)

    # ------------------------------------------------------------------ estado
    @property
    def memory(self):
        return self.backend.memory

    def state(self) -> dict[str, Any]:
        return {
            "agent": getattr(self.backend.spec, "id", ""),
            "model": self.backend.gateway.config.spec,
            "models": self.model_specs(),
            "suggestions": [list(item) for item in self.backend.spec.suggestions],
            "session": self.memory.session_id,
            "messages": self._messages_with_extras(),
            "sessions": [
                {"id": s.id, "count": s.count, "updated_at": s.updated_at, "preview": _clip(s.preview, 60), "title": s.title,
                 "starred": s.starred, "folder": s.folder}
                for s in self.memory.sessions()
            ],
        }

    def _messages_with_extras(self) -> list[dict[str, Any]]:
        """Mensagens para a página, com anexos e arquivos consultados de cada resposta. `self.messages` não muda."""
        messages: list[dict[str, Any]] = [dict(m) for m in self.messages]
        stores = {"attachments": self.attachments, "documents": self.document_sources}
        if not any(stores.values()):
            return messages
        try:
            records = self.memory.storage.get_messages(self.memory.session_id)
            ids = [r.id for r in records]
            for field, store in stores.items():
                if store is None:
                    continue
                found = store.for_records(ids)
                for message, record in zip(messages, records):
                    same = message["content"].strip() == record.content
                    if same and message["role"] == "assistant" and record.id in found:
                        message[field] = found[record.id]
        except Exception:
            logger.exception("failed to attach the extras to the messages")
        return messages

    def _prune_files(self) -> None:
        """Apaga os anexos e os arquivos consultados das mensagens que não existem mais."""
        stores = [store for store in (self.attachments, self.document_sources) if store is not None]
        if not stores:
            return
        try:
            ids = {record.id for record in self.memory.storage.get_messages()}
            for store in stores:
                store.prune(ids)
        except Exception:
            logger.exception("failed to clean up the files of removed messages")

    def model_specs(self) -> list[str]:
        """Modelos oferecidos (os mesmos do /modello da CLI); o atual entra na lista mesmo se não for um deles."""
        specs = [m.spec for m in AVAILABLE_MODELS]
        current = self.backend.gateway.config.spec
        return specs if current in specs else [current, *specs]

    def set_model(self, choice: str) -> str | None:
        """Troca o modelo como o /modello da CLI: reconstrói agente e gateway; em caso de erro mantém o anterior.
        Devolve None se deu certo, ou a mensagem de erro."""
        if not self._busy.acquire(blocking=False):
            return "a response is in progress: wait for it to finish"
        try:
            current = self.backend.gateway.config
            new_config = resolve_choice(choice, AVAILABLE_MODELS, current)
            if new_config is None:
                logger.warning("model change refused: %r is not in the provider:model format", choice)
                return "invalid model: use the provider:model format"
            if new_config.spec == current.spec:
                return None
            try:
                agent, gateway = self.backend.create_agent(new_config)
            except Exception as e:
                logger.exception("could not switch the model to %s", new_config.spec)
                return f"cannot use {new_config.spec}: {type(e).__name__}: {str(e).strip()[:200]}"
            self.backend.agent, self.backend.gateway = agent, gateway
            self.backend.startup_error = None
            logger.info("model changed: %s → %s", current.spec, new_config.spec)
            return None
        finally:
            self._busy.release()

    def state_agent(self) -> str:
        """Id do agente em uso."""
        return getattr(self.backend.spec, "id", "")

    def set_agent(self, agent_id: str) -> str | None:
        """Troca o agente da conversa. Cada agente tem a própria memória e as próprias conversas: trocar não leva o
        histórico atual junto (ele continua salvo no agente de origem) e abre uma conversa nova no destino.
        Recusada enquanto há um turno em andamento. Devolve None se deu certo, ou a mensagem de erro."""
        if not self._busy.acquire(blocking=False):
            return "a reply is in progress: wait for it to finish"
        try:
            try:
                spec = load_agent(agent_id)
            except Exception as e:
                logger.warning("agent switch refused: %r: %s", agent_id, e)
                return f"invalid agent: {str(e).strip()[:200]}"
            previous = getattr(self.backend.spec, "id", None)
            if spec.id == previous:
                return None
            runtime = self._runtimes.get(spec.id)
            if runtime is None:
                logger.info("starting agent %s", spec.id)
                try:
                    runtime = self._start_runtime(spec)
                except Exception as e:
                    logger.exception("could not start agent %s", spec.id)
                    return f"cannot start {spec.id}: {type(e).__name__}: {str(e).strip()[:200]}"
                self._runtimes[spec.id] = runtime
            runtime.memory.new_session()
            self.backend = runtime
            self.messages = []
            self.attachments = getattr(runtime, "attachments", None)
            self.document_sources = getattr(runtime, "document_sources", None)
            self._usage = None
            logger.info("agent changed: %s → %s · new session %s", previous, spec.id, getattr(runtime.memory, "session_id", "?"))
            return None
        finally:
            self._busy.release()

    def new_session(self) -> bool:
        if not self._busy.acquire(blocking=False):
            return False
        try:
            self.messages = []
            self.memory.new_session()
            logger.info("new session %s", getattr(self.memory, "session_id", "?"))
            return True
        finally:
            self._busy.release()

    def rename_session(self, session_id: str, title: str) -> bool:
        if not any(s.id == session_id for s in self.memory.sessions()):
            return False
        self.memory.rename_session(session_id, title)
        logger.info("session %s renamed to %r", session_id, _clip(title, 60) or "(automatic)")
        return True

    def star_session(self, session_id: str, starred: bool) -> bool:
        """Fixa ou solta uma sessão salva. False se ela não existir ou a gravação falhar."""
        try:
            if not any(s.id == session_id for s in self.memory.sessions()):
                return False
            self.memory.star_session(session_id, starred)
            logger.info("session %s %s", session_id, "pinned" if starred else "unpinned")
            return True
        except (OSError, StorageError):
            logger.exception("could not pin session %s", session_id)
            return False

    def set_folder(self, session_ids: list[str], folder: str) -> bool:
        """Move sessões salvas para uma pasta. False se alguma não existir ou a gravação falhar."""
        try:
            known = {s.id for s in self.memory.sessions()}
            if not session_ids or not known.issuperset(session_ids):
                return False
            self.memory.set_folder(session_ids, folder)
            logger.info("%d session(s) moved to folder %r", len(session_ids), _clip(folder, 60) or "(none)")
            return True
        except (OSError, StorageError):
            logger.exception("could not move sessions to a folder")
            return False

    def can_replace(self) -> bool:
        """Há uma pergunta e uma resposta no fim da conversa que possam ser refeitas."""
        try:
            return [m.get("role") for m in self.messages[-2:]] == ["user", "assistant"]
        except Exception:
            logger.exception("failed to check the last turn")
            return False

    def stop(self) -> bool:
        """Pede o fim do turno em andamento. False se não houver turno."""
        try:
            if not self._busy.locked():
                return False
            self._stop.set()
            handle = self._handle
            if handle is not None:
                handle.cancel()
            logger.info("stop requested for the running turn")
            return True
        except Exception:
            logger.exception("failed to stop the turn")
            return False

    def usage(self, period: str) -> dict[str, Any]:
        """Resumo de uso do período (`7d`, `30d`, `all`) a partir do rastreamento."""
        try:
            if self._usage is None:
                options = getattr(self.backend.tracer, "options", None)
                self._usage = UsageReport(getattr(options, "base_dir", None), getattr(options, "enabled", False))
            return self._usage.build(period)
        except Exception:
            logger.exception("failed to compute the usage")
            raise

    def export(self) -> dict[str, Any]:
        """Todas as conversas salvas, com as mensagens, para o usuário baixar."""
        try:
            return {
                "exported_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "sessions": [
                    {"id": s.id, "title": s.title or _clip(s.preview, 80), "starred": s.starred, "folder": s.folder,
                     "updated_at": s.updated_at,
                     "messages": [{"role": "user" if m.role == "human" else "assistant", "content": m.content,
                                   "created_at": m.created_at} for m in self.memory.storage.get_messages(s.id)]}
                    for s in self.memory.sessions()
                ],
            }
        except Exception:
            logger.exception("failed to export the conversations")
            raise

    def delete_session(self, session_id: str) -> bool:
        """Apaga uma sessão salva (a mesma da CLI). Se era a que está aberta, a conversa volta ao início."""
        if not self._busy.acquire(blocking=False):
            return False
        try:
            if not any(s.id == session_id for s in self.memory.sessions()):
                return False
            was_current = session_id == self.memory.session_id
            self.memory.delete_session(session_id)
            self._prune_files()
            if was_current:
                self.messages = []
            logger.info("session %s deleted%s", session_id, " (it was the open one)" if was_current else "")
            return True
        finally:
            self._busy.release()

    def delete_all_sessions(self) -> bool:
        if not self._busy.acquire(blocking=False):
            return False
        try:
            self.memory.delete_all_sessions()
            self._prune_files()
            self.messages = []
            logger.info("all sessions deleted")
            return True
        finally:
            self._busy.release()

    def resume(self, session_id: str) -> bool:
        if not self._busy.acquire(blocking=False):
            return False
        try:
            if not self.memory.resume(session_id):
                return False
            self.messages = self.memory.history()
            logger.info("session %s resumed · %d messages", session_id, len(self.messages))
            return True
        finally:
            self._busy.release()

    # ------------------------------------------------------------------- turno
    def send(self, text: str, *, debug: bool = False, replace_last: bool = False,
             instructions: str = "", scope: dict[str, Any] | None = None) -> Iterator[dict[str, Any]] | None:
        """Inicia um turno. Devolve o iterador de eventos, ou None se já há um turno em andamento.
        `debug` inclui também os eventos DEBUG (por padrão vão só os PRIMARY e SECONDARY).
        `replace_last` refaz a última troca; sem uma troca para refazer devolve None.
        `instructions` são as preferências do usuário para este turno (não entram no histórico salvo).
        `scope` são outros valores de `configurable` que valem só para este turno."""
        if not self._busy.acquire(blocking=False):
            return None
        if replace_last and not self.can_replace():
            self._busy.release()
            return None
        self._stop.clear()
        events: queue.Queue[dict[str, Any] | None] = queue.Queue()
        extra = instructions.strip()[:MAX_INSTRUCTIONS]
        threading.Thread(target=self._run, args=(text, events, debug, replace_last, extra, scope),
                         daemon=True).start()

        def drain() -> Iterator[dict[str, Any]]:
            while (event := events.get()) is not None:
                yield event
        return drain()

    def _run(self, text: str, events: queue.Queue, debug: bool = False, replace_last: bool = False,
             instructions: str = "", scope: dict[str, Any] | None = None) -> None:
        backend = self.backend
        limit = Visibility.DEBUG if debug else Visibility.SECONDARY
        previous = list(self.messages)
        history = previous[:-2] if replace_last else previous
        self.messages = [*history, {"role": "user", "content": text}]
        started = time.time() - CLOCK_SLACK_SECONDS
        clock = time.perf_counter()
        touched: dict[str, bool] = {}
        try:
            logger.info("turn started · agent %s · model %s · session %s · %d chars%s", getattr(backend.spec, "id", "?"),
                        backend.gateway.config.spec if backend.gateway else "?", getattr(backend.memory, "session_id", "?"), len(text),
                        " · regenerating" if replace_last else "")
            logger.debug("user message: %s", _clip(text, 300))
            if backend.agent is None:
                raise RuntimeError(f"the model is not available ({backend.startup_error}). Check the API key of the provider.")
            streamer = AgentStreamer(backend.agent, backend.gateway, options=backend.stream_options, channel=backend.toolkit.channel,
                                    tracer=backend.tracer, origin="web")
            configurable = {**(scope or {}), **({CONFIG_KEY: instructions} if instructions else {})}
            options = {"config": {"configurable": configurable}} if configurable else {}
            handle = streamer.start(list(self.messages), **options)   # cópia: o LangGraph converte a lista no lugar
            self._handle = handle
            if self._stop.is_set():
                handle.cancel()
            run_end: dict[str, Any] | None = None
            partial: dict[str, str] = {}
            for ev in handle:
                self._audit.record(ev)
                if ev.kind == EventKind.RUN:
                    if ev.phase == Phase.END:
                        run_end = ev.to_dict()   # segurado: só sai depois de gravar a sessão e com as métricas
                    continue   # START não interessa à página; ERROR/CANCELLED viram o erro de `res.error`
                self._collect_partial(partial, ev)
                self._collect_file(touched, ev)
                if ev.visibility <= limit:
                    events.put(ev.to_dict())
            res = handle.result
            if res.error is not None:
                raise res.error
            if res.cancelled:
                self._finish_cancelled(text, handle, partial, previous, replace_last, events, touched, started)
                logger.info("turn cancelled by the user after %.1f s", time.perf_counter() - clock)
                return
            manage_result_json(res.state)
            answer = res.answer
            if not (answer or "").strip():
                raise RuntimeError("the agent returned no response")
            self.messages.append({"role": "assistant", "content": answer})
            files = self._capture(touched, started)
            self._record(text, answer, replace_last, events, files, res.documents)
            end = run_end or _own_event(EventKind.RUN, Phase.END)
            end["kind"], end["phase"] = str(EventKind.RUN), str(Phase.END)
            end["data"] = {**(end.get("data") or {}), "answer": answer, "sources": res.sources,
                           "documents": res.documents, "metrics": format_metrics(res.report, res.stats), "attachments": files}
            events.put(end)
            logger.info("turn finished in %.1f s%s", time.perf_counter() - clock, self._stats_line(res.stats, len(answer), files))
        except Exception as e:
            logger.exception("turn failed after %.1f s", time.perf_counter() - clock)
            self.messages = previous   # mantém o histórico consistente
            events.put(_own_event(EventKind.RUN, Phase.ERROR, error=f"{type(e).__name__}: {str(e).strip() or '(no message)'}"))
        finally:
            self._handle = None
            self._busy.release()
            events.put(None)

    @staticmethod
    def _stats_line(stats: Any, answer_chars: int, files: list[dict[str, Any]]) -> str:
        """Resumo do turno para o log: " · 3 model calls · 2 tools · ..." (o que for zero não aparece)."""
        counts = [(getattr(stats, "n_llm_calls", 0), "model calls"), (getattr(stats, "n_tools", 0), "tools"),
                  (getattr(stats, "n_subagents", 0) + getattr(stats, "n_dynamic_subagents", 0), "subagents"),
                  (getattr(stats, "errors", 0), "errors"), (len(files), "files")]
        parts = [f"{n} {name}" for n, name in counts if n]
        parts.append(f"answer {answer_chars} chars")
        return " · " + " · ".join(parts)

    def _finish_cancelled(self, text: str, handle: Any, partial: dict[str, str], previous: list[dict[str, str]],
                          replace_last: bool, events: queue.Queue, touched: dict[str, bool], started: float) -> None:
        """Encerra um turno parado: grava o texto que já tinha chegado ou, sem texto, volta ao que havia antes."""
        try:
            handle.join(STOP_WAIT_SECONDS)
            res = handle.result
            answer = res.answer if (res.answer or "").strip() else "".join(partial.values())
            data: dict[str, Any] = {"cancelled": True, "answer": answer, "sources": res.sources,
                                    "documents": res.documents}
            if answer.strip():
                self.messages.append({"role": "assistant", "content": answer})
                data["attachments"] = self._capture(touched, started)
                self._record(text, answer, replace_last, events, data["attachments"], res.documents)
            else:
                self.messages = previous
                data.update(discarded=True, answer="")
            events.put(_own_event(EventKind.RUN, Phase.END, data=data))
        except Exception:
            logger.exception("failed to wrap up the stopped turn")
            raise

    def _collect_partial(self, partial: dict[str, str], ev: Any) -> None:
        """Acumula em `partial` o texto da resposta do principal; texto intermediário (antes de uma tool) sai."""
        try:
            if ev.kind != EventKind.RESPONSE or ev.agent != "main":
                return
            if ev.phase == Phase.DELTA:
                partial[ev.id] = partial.get(ev.id, "") + str(ev.data.get("text") or "")
            elif ev.phase == Phase.END and ev.data.get("final") is False:
                partial.pop(ev.id, None)
        except Exception:
            logger.exception("failed to accumulate the partial text")

    def _collect_file(self, touched: dict[str, bool], ev: Any) -> None:
        """Anota em `touched` (caminho -> precisa ter mudado) os arquivos gravados ou anexados com sucesso."""
        try:
            if ev.phase != Phase.END:
                return
            if ev.kind == EventKind.FILE and ev.data.get("op") in WRITE_OPS and ev.data.get("path"):
                touched.setdefault(str(ev.data["path"]), True)
            elif ev.kind == EventKind.TOOL and ev.name == ATTACH_TOOL and (ev.args or {}).get("path"):
                touched[str(ev.args["path"])] = False
        except Exception:
            logger.exception("failed to note the file of the event")

    def _capture(self, touched: dict[str, bool], started: float) -> list[dict[str, Any]]:
        """Copia os arquivos anotados no estado em que terminaram o turno."""
        if self.attachments is None:
            return []
        files = (self.attachments.capture(path, since=started if must_change else None)
                 for path, must_change in touched.items())
        return [meta for meta in files if meta is not None]

    def _record(self, text: str, answer: str, replace_last: bool, events: queue.Queue,
                files: list[dict[str, Any]], documents: list[dict[str, Any]]) -> None:
        """Grava a troca na sessão e liga anexos e arquivos consultados a ela; falha vira aviso e não derruba a resposta."""
        try:
            save = self.memory.replace_last_turn if replace_last else self.memory.record_turn
            answer_id = save(text, answer)
            if self.attachments is not None and files:
                self.attachments.link(answer_id, files)
            if self.document_sources is not None and documents:
                self.document_sources.link(answer_id, documents)
            if replace_last:
                self._prune_files()
        except Exception as e:
            logger.exception("failed to save the session")
            events.put(_own_event(EventKind.NOTICE, Phase.INFO, data={"message": f"saving failed: {e}"}))
