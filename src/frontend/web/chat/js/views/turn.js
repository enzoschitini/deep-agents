import { logger } from "../core/log.js";
import { copyButton } from "../ui/clipboard.js";
import { el, iconButton } from "../ui/dom.js";
import { fileCard } from "./files/card.js";
import { sourceShelf } from "./files/sources.js";
import { ActivityTimeline } from "./timeline.js";

const log = logger("turn");

const NOT_ACTIVITY = new Set(["response", "reasoning", "run", "notice", "sources", "tool_args"]);

/** Una risposta dell'agente: passaggi, testo, fonti e azioni. `outcome` dice com'è finito il turno. */
export class TurnView {
  constructor({ markdown, onNotice = () => {}, onChange = () => {}, onOpenFile = () => {} }) {
    this.markdown = markdown;
    this.onOpenFile = onOpenFile;
    this.files = [];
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

  static saved(text, markdown, { files, documents, onOpenFile } = {}) {
    const view = new TurnView({ markdown, onOpenFile });
    view.text = text;
    view.outcome = "done";
    view.render();
    view.showFiles(files);
    view.showDocuments(documents);
    view.showActions();
    return view;
  }

  begin() {
    this.timeline = new ActivityTimeline(this.markdown);
    this.node.prepend(this.timeline.node);
    this.mark.classList.add("working");
    this.mark.setAttribute("aria-label", "The agent is working");
  }

  handle(event) {
    try {
      if (event.kind === "response") this.onResponse(event);
      else if (event.kind === "reasoning") this.onReasoning(event);
      else if (event.kind === "sources") {
        this.showSources(event.data?.sources);
        this.showDocuments(event.data?.documents);
      }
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
      this.errorMessage = event.error || "error";
      this.outcome = "failed";
      return;
    }
    if (event.phase !== "end") return;
    const data = event.data || {};
    this.outcome = data.discarded ? "discarded" : "done";
    if (data.answer != null) this.text = data.answer;
    this.render();
    this.showFiles(data.attachments);
    this.showSources(data.sources);
    this.showDocuments(data.documents);
    this.settle(!data.cancelled);
    if (data.cancelled) this.note("Response stopped.");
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

  showFiles(files) {
    if (!files?.length || this.extra.querySelector(".files")) return;
    this.files = files;
    this.extra.prepend(el("div", { class: "files" }, ...files.map((file) => fileCard(file, this.onOpenFile))));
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
    const files = this.extra.querySelector(".files");
    if (files) files.after(list);
    else this.extra.prepend(list);
  }

  showDocuments(documents) {
    if (!documents?.length || this.extra.querySelector(".documents")) return;
    const box = sourceShelf(documents);
    const previous = this.extra.querySelector(".sources") || this.extra.querySelector(".files");
    if (previous) previous.after(box);
    else this.extra.prepend(box);
  }

  note(message) {
    this.extra.append(el("p", { class: "note", text: message }));
  }

  showActions(metrics) {
    this.actions.replaceChildren(copyButton("Copy", () => this.text));
    if (metrics) this.actions.append(el("span", { class: "metrics", text: metrics, title: metrics }));
    this.actions.hidden = false;
  }

  setRetry(onRetry) {
    this.actions.querySelector(".retry")?.remove();
    if (!onRetry) return;
    const button = iconButton("retry", "Retry", "action retry", onRetry);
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
      const box = el("div", { class: "error", role: "alert" }, el("span", { text: `Error: ${message}` }));
      if (onRetry) box.append(el("button", { type: "button", class: "btn", text: "Retry", onclick: onRetry }));
      this.extra.append(box);
    } catch (error) {
      log.error("errore non mostrato", message, error);
    }
  }
}
