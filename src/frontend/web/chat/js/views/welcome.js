import { logger } from "../core/log.js";
import { developerCard } from "../ui/developer.js";
import { el, icon } from "../ui/dom.js";

const log = logger("welcome");
const SEEN_KEY = "deep-agents:welcome-seen";

const HIGHLIGHTS = [
  { title: "Agents that plan and delegate", text: "The main agent splits the work among subagents, and you watch every step live." },
  { title: "Real answers from the web", text: "Research with sources you can open and check, not guesses." },
  { title: "Applications one click away", text: "Ready-made tools like Parser and Image Studio, built on the same agents." },
  { title: "Everything stays on your machine", text: "Every run is traced locally: tokens, cost and errors. Nothing leaves your computer." },
];

/**
 * Janela de boas-vindas mostrada ao entrar: uma visão geral do produto.
 * Aparece uma vez por aba (sessionStorage); `?welcome` força a abertura.
 */
export class WelcomeDialog {
  constructor({ node, onStart }) {
    this.node = node;
    this.onStart = onStart;
  }

  showOnEntry() {
    if (!this.shouldShow()) return;
    this.open();
  }

  shouldShow() {
    if (new URLSearchParams(location.search).has("welcome")) return true;
    try {
      return sessionStorage.getItem(SEEN_KEY) === null;
    } catch (error) {
      log.error("sessionStorage non disponibile", error);
      return true;
    }
  }

  open() {
    try {
      this.node.replaceChildren(this.render());
      this.node.onclose = () => this.markSeen();
      this.node.onclick = (event) => { if (event.target === this.node) this.node.close(); };
      this.node.showModal();
      this.trackScroll(this.node.querySelector(".welcome-list"));
      this.node.querySelector(".welcome")?.focus();  // foco no painel: Tab chega aos botões sem anel ao abrir
    } catch (error) {
      log.error("finestra di benvenuto non aperta", error);
    }
  }

  /** Esmaece a borda da lista quando há mais itens além dela (sem barra de rolagem). */
  trackScroll(list) {
    if (!list) return;
    const update = () => {
      const hidden = list.scrollHeight - list.clientHeight;
      list.classList.toggle("more-above", hidden > 1 && list.scrollTop > 1);
      list.classList.toggle("more-below", hidden > 1 && list.scrollTop < hidden - 1);
    };
    list.addEventListener("scroll", update, { passive: true });
    new ResizeObserver(update).observe(list);
    update();
  }

  markSeen() {
    try {
      sessionStorage.setItem(SEEN_KEY, "1");
    } catch (error) {
      log.error("benvenuto non registrato", error);
    }
  }

  render() {
    const close = () => this.node.close();
    const start = () => { close(); this.onStart?.(); };
    return el("div", { class: "welcome", tabindex: "-1" },
      el("div", { class: "welcome-hero" },
        el("img", { src: "assets/welcome.jpg", alt: "Dante and Virgil in the mist", width: "1120", height: "466" }),
      ),
      el("div", { class: "welcome-body" },
        el("p", { class: "welcome-eyebrow", text: "Trasumanar · AI Ecosystem" }),
        el("h2", { id: "welcomeTitle", text: "Go beyond what one assistant can do" }),
        el("p", {
          class: "welcome-lead",
          text: "A team of AI agents that plan, delegate and use tools to turn a question into finished work: research, posts, analyses and more.",
        }),
        el("h3", { text: "What you can do here" }),
        el("ul", { class: "welcome-list" }, ...HIGHLIGHTS.map((item) =>
          el("li", {},
            el("span", { class: "welcome-check" }, icon("check")),
            el("span", {},
              el("strong", { text: item.title }),
              el("span", { class: "welcome-hint", text: item.text }),
            ),
          ),
        )),
      ),
      el("div", { class: "welcome-developer" }, developerCard()),
      el("div", { class: "welcome-actions" },
        el("button", { type: "button", class: "welcome-btn", text: "Close", onclick: close }),
        el("button", { type: "button", class: "welcome-btn welcome-start", text: "Start a conversation", onclick: start }),
      ),
    );
  }
}
