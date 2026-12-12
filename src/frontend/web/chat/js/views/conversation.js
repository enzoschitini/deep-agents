import { logger } from "../core/log.js";
import { copyButton } from "../ui/clipboard.js";
import { byId, el, iconButton } from "../ui/dom.js";
import { MessageRail } from "./message_rail.js";
import { TurnView } from "./turn.js";

const log = logger("conversation");
const NEAR_BOTTOM = 80;
const REVEAL_GAP = 12;

export function greeting(name, date = new Date()) {
  const hour = date.getHours();
  const part = hour < 12 ? "morning" : hour < 18 ? "afternoon" : "evening";
  return name ? `Good ${part}, ${name}` : `Good ${part}`;
}

/** Home o cronologia. `onResend(testo)` rifà l'ultimo scambio; lo scorrimento segue solo chi è già in fondo. */
export class ConversationView {
  constructor({ markdown, onNotice, onResend, isSendKey, onOpenFile }) {
    this.onOpenFile = onOpenFile;
    this.isSendKey = isSendKey;
    this.markdown = markdown;
    this.onNotice = onNotice;
    this.onResend = onResend;
    this.main = byId("main");
    this.scroller = byId("scroll");
    this.thread = byId("thread");
    this.jump = byId("toBottom");
    this.greetingText = byId("greetingText");
    this.turns = new WeakMap();
    this.follow = true;
    this.scroller.addEventListener("scroll", () => this.onScroll(), { passive: true });
    this.jump.addEventListener("click", () => this.toBottom(true));
    this.rail = new MessageRail({
      node: byId("messageRail"), scroller: this.scroller, thread: this.thread,
      onSelect: (node) => this.reveal(node),
    });
  }

  showHome(name) {
    this.main.dataset.view = "home";
    this.thread.replaceChildren();
    this.greetingText.textContent = greeting(name);
    this.jump.hidden = true;
  }

  showMessages(messages) {
    try {
      this.main.dataset.view = "chat";
      this.thread.replaceChildren(...messages.map((message) => (message.role === "user"
        ? this.userNode(message.content)
        : this.savedNode(message))));
      this.refreshActions();
      this.toBottom(true);
    } catch (error) {
      log.error("cronologia non disegnata", error);
    }
  }

  userNode(text, saved = true) {
    const node = el("div", { class: "message user", "data-saved": saved },
      el("div", { class: "bubble", text }),
      el("div", { class: "actions" }, copyButton("Copy", () => text)));
    node.dataset.text = text;
    return node;
  }

  savedNode(message) {
    const view = TurnView.saved(message.content, this.markdown,
      { files: message.attachments, documents: message.documents, onOpenFile: this.onOpenFile });
    view.node.dataset.saved = "";
    this.turns.set(view.node, view);
    return view.node;
  }

  startTurn(text, { replaceLast = false } = {}) {
    this.main.dataset.view = "chat";
    if (replaceLast) {
      this.thread.lastElementChild?.remove();
      this.thread.lastElementChild?.remove();
    }
    this.clearTurnActions();
    const user = this.userNode(text, false);
    const view = new TurnView({
      markdown: this.markdown, onNotice: this.onNotice, onChange: () => this.toBottom(), onOpenFile: this.onOpenFile,
    });
    view.begin();
    this.turns.set(view.node, view);
    this.thread.append(user, view.node);
    this.toBottom(true);
    return { user, view };
  }

  markSaved(turn) {
    turn.user.dataset.saved = "";
    turn.view.node.dataset.saved = "";
    this.refreshActions();
  }

  clearTurnActions() {
    for (const button of this.thread.querySelectorAll(".edit")) button.remove();
    for (const node of this.thread.querySelectorAll(".message.assistant")) this.turns.get(node)?.setRetry(null);
  }

  refreshActions() {
    this.clearTurnActions();
    const answer = this.thread.lastElementChild;
    const question = answer?.previousElementSibling;
    const pair = answer?.matches(".assistant[data-saved]") && question?.matches(".user[data-saved]");
    if (!pair) return;
    const text = question.dataset.text;
    this.turns.get(answer)?.setRetry(() => this.onResend(text));
    question.querySelector(".actions").prepend(iconButton("pencil", "Edit", "action edit", () => this.edit(question)));
  }

  edit(node) {
    if (node.querySelector(".editor")) return;
    const bubble = node.querySelector(".bubble");
    const actions = node.querySelector(".actions");
    const area = el("textarea", { "aria-label": "Edit message" });
    area.value = node.dataset.text;
    const close = () => {
      editor.remove();
      bubble.hidden = actions.hidden = false;
    };
    const save = () => {
      const value = area.value.trim();
      if (!value) return;
      if (this.onResend(value) !== false) close();
    };
    const editor = el("div", { class: "editor" }, area,
      el("div", { class: "editor-actions" },
        el("span", { class: "editor-note", text: "The current response will be replaced." }),
        el("button", { type: "button", class: "btn", text: "Cancel", onclick: close }),
        el("button", { type: "button", class: "btn btn-primary", text: "Save", onclick: save })));
    area.addEventListener("keydown", (event) => {
      if (event.key === "Escape") close();
      else if (this.isSendKey(event)) {
        event.preventDefault();
        save();
      }
    });
    bubble.hidden = actions.hidden = true;
    node.append(editor);
    area.focus();
    area.setSelectionRange(area.value.length, area.value.length);
  }

  distance() {
    return this.scroller.scrollHeight - this.scroller.scrollTop - this.scroller.clientHeight;
  }

  onScroll() {
    this.follow = this.distance() < NEAR_BOTTOM;
    this.jump.hidden = this.follow || this.main.dataset.view !== "chat";
  }

  reveal(node) {
    try {
      const top = this.scroller.scrollTop + node.getBoundingClientRect().top
        - this.scroller.getBoundingClientRect().top - REVEAL_GAP;
      const instant = this.thread.querySelector(".mark.working")
        || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      this.follow = false;
      this.scroller.scrollTo({ top, behavior: instant ? "instant" : "smooth" });
      node.classList.remove("revealed");
      void node.offsetWidth;
      node.classList.add("revealed");
    } catch (error) {
      log.error("messaggio non raggiunto", error);
    }
  }

  toBottom(force = false) {
    if (force) this.follow = true;
    if (this.follow) this.scroller.scrollTop = this.scroller.scrollHeight;
    this.jump.hidden = this.follow || this.main.dataset.view !== "chat";
  }
}
