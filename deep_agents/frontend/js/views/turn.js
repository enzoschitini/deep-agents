import { logger } from "../core/log.js";
import { copyButton } from "../ui/clipboard.js";
import { el, iconButton } from "../ui/dom.js";
import { ActivityTimeline } from "./timeline.js";

const log = logger("turn");

const NOT_ACTIVITY = new Set(["response", "reasoning", "run", "notice", "sources", "tool_args"]);

/** Una risposta dell'agente: passaggi, testo, fonti e azioni. `outcome` dice com'è finito il turno. */
export class TurnView {
  constructor({ markdown, onNotice = () => {}, onChange = () => {} }) {
    this.markdown = markdown;
    this.onNotice = onNotice;
    this.onChange = onChange;
    this.text = "";
    this.responseId = null;
    this.queued = false;
    this.outcome = null;
    this.errorMessage = "";
    this.timeline = null;
    this.answer = el("div", { class: "answer" });
    this.extra = el("div");
    this.actions = el("div", { class: "actions" });
    this.actions.hidden = true;
    this.mark = el("span", { class: "mark", "aria-hidden": "true" });
    this.node = el("div", { class: "message assistant" }, this.answer, this.extra, this.actions, this.mark);
  }

  static saved(text, markdown) {
    const view = new TurnView({ markdown });
    view.text = text;
    view.outcome = "done";
    view.render();
    view.showActions();
    return view;
  }

  begin() {
    this.timeline = new ActivityTimeline(this.markdown);
    this.node.prepend(this.timeline.node);
    this.mark.classList.add("working");
    this.mark.setAttribute("aria-label", "L'agente sta lavorando");
  }

  handle(event) {
    try {
      if (event.kind === "response") this.onResponse(event);
      else if (event.kind === "reasoning") this.onReasoning(event);
      else if (event.kind === "sources") this.showSources(event.data?.sources);
      else if (event.kind === "notice") this.onNotice(event.data?.message || event.label);
      else if (event.kind === "run") this.onRun(event);
      else if (!NOT_ACTIVITY.has(event.kind)) this.timeline?.upsert(event);
      this.onChange();
    } catch (error) {
      log.error("evento non gestito", event, error);
    }
  }

  onResponse(event) {
    if (event.agent && event.agent !== "main") return;
    const data = event.data || {};
    if (event.phase === "delta") {
      if (this.responseId !== null && event.id !== this.responseId) this.text = "";
      this.responseId = event.id;
      this.text += data.text || "";
      this.queueRender();
    } else if (event.phase === "end") {
      const full = data.text ?? this.text;
      if (data.final === false) {
        this.timeline?.thought(full);
        this.text = "";
        this.responseId = null;
      } else {
        this.text = full;
      }
      this.render();
    }
  }

  onReasoning(event) {
    if (event.agent && event.agent !== "main") return;
    this.timeline?.reasoning(event.id, event.data?.text || "");
  }

  onRun(event) {
    if (event.phase === "error") {
      this.errorMessage = event.error || "errore";
      this.outcome = "failed";
      return;
    }
    if (event.phase !== "end") return;
    const data = event.data || {};
    this.outcome = data.discarded ? "discarded" : "done";
    if (data.answer != null) this.text = data.answer;
    this.render();
    this.showSources(data.sources);
    this.settle(!data.cancelled);
    if (data.cancelled) this.note("Risposta interrotta.");
    if (this.outcome === "done") this.showActions(data.metrics);
  }

  queueRender() {
    if (this.queued) return;
    this.queued = true;
    requestAnimationFrame(() => {
      if (!this.queued) return;
      this.render();
      this.onChange();
    });
  }

  render() {
    this.queued = false;
    this.answer.replaceChildren(this.markdown.render(this.text));
  }

  showSources(sources) {
    if (!sources?.length || this.extra.querySelector(".sources")) return;
    const list = el("div", { class: "sources" });
    for (const source of sources) {
      const domain = String(source.domain || "").replace(/^www\./, "");
      const safe = /^https?:/i.test(source.url || "");
      list.append(el("a", {
        class: "source", href: safe ? source.url : undefined, target: "_blank", rel: "noopener noreferrer",
        title: source.title || source.url,
      },
      el("span", { class: "source-badge", text: (domain || "?").slice(0, 1) }),
      el("span", { class: "source-domain", text: domain || source.title || source.url })));
    }
    this.extra.prepend(list);
  }

  note(message) {
    this.extra.append(el("p", { class: "note", text: message }));
  }

  showActions(metrics) {
    this.actions.replaceChildren(copyButton("Copia", () => this.text));
    if (metrics) this.actions.append(el("span", { class: "metrics", text: metrics, title: metrics }));
    this.actions.hidden = false;
  }

  setRetry(onRetry) {
    this.actions.querySelector(".retry")?.remove();
    if (!onRetry) return;
    const button = iconButton("retry", "Riprova", "action retry", onRetry);
    this.actions.insertBefore(button, this.actions.querySelector(".metrics"));
  }

  settle(ok) {
    this.mark.classList.remove("working");
    this.mark.removeAttribute("aria-label");
    if (this.timeline?.empty) this.timeline.node.remove();
    else this.timeline?.close(ok);
  }

  fail(message, onRetry) {
    try {
      this.outcome = "failed";
      this.render();
      this.settle(false);
      const box = el("div", { class: "error", role: "alert" }, el("span", { text: `Errore: ${message}` }));
      if (onRetry) box.append(el("button", { type: "button", class: "btn", text: "Riprova", onclick: onRetry }));
      this.extra.append(box);
    } catch (error) {
      log.error("errore non mostrato", message, error);
    }
  }
}
