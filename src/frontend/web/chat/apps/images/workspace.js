import { el, icon } from "../../js/ui/dom.js";
import { logger } from "../../js/core/log.js";
import { appIcon } from "../../js/views/app_icon.js";
import { Thread } from "./chat.js";
import { Lightbox } from "./lightbox.js";
import { Panel } from "./panel.js";
import { downloadImage } from "./download.js";
import { simulateGeneration } from "./simulate.js";
import { DraftStore, SUGGESTIONS, estimate, money, styleById } from "./state.js";

const log = logger("images:workspace");
const SAVE_DELAY = 300;
const INPUT_MAX = 180;
const CONFIRM_MS = 3000;
/** Campos da configuração que descrevem "como a imagem foi feita" (ao reutilizar ou variar). */
const LOOK = ["model", "quality", "ratio", "tier", "customW", "customH", "style", "temperature", "guidance", "steps", "negative", "systemPrompt", "enhance"];

const pickLook = (config) => Object.fromEntries(LOOK.map((key) => [key, config[key]]));
const shorten = (text, max = 60) => (text.length > max ? `${text.slice(0, max - 1)}…` : text);

/**
 * Tela do Image Studio: chat com as imagens ao centro, configurações à direita.
 * Primeira versão simulada: as imagens são desenhadas no navegador (`art.js`) e nada vai para um modelo.
 */
export default class ImagesWorkspace {
  constructor({ id = "images", name = "Image Studio", service, onBack, menuButton, notify }) {
    Object.assign(this, { id, name, service, onBack, menuButton, notify });
    this.draft = new DraftStore();
    this.running = false;
    this.abort = null;
    this.saveTimer = null;
    this.confirmTimer = null;
    this.build();
  }

  build() {
    this.panel = new Panel({ draft: this.draft, onNotice: (text) => this.notify(text), onChange: () => this.changed() });
    this.thread = new Thread({
      draft: this.draft, onPick: (text) => this.fill(text),
      actions: {
        open: (entry) => this.lightbox.show(this.draft.gallery(), entry.image.id),
        download: (entry) => this.download(entry),
        vary: (entry) => this.vary(entry),
        reuse: (entry) => this.reuse(entry),
        regenerate: (message) => this.regenerate(message),
        copyPrompt: (message) => this.copy(message.prompt),
        removeImage: (entry) => this.removeImage(entry),
        removeMessage: (message) => this.removeMessage(message),
      },
    });
    this.lightbox = new Lightbox({
      actions: { download: (entry) => this.download(entry), vary: (entry) => this.vary(entry), reuse: (entry) => this.reuse(entry) },
    });

    this.input = el("textarea", { class: "iw-input", rows: 1, placeholder: "Describe the image you want to see…", "aria-label": "Image prompt", maxlength: 1500 });
    this.input.addEventListener("input", () => this.syncInput());
    this.input.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        this.submit();
      } else if (event.key === "Escape" && this.running) this.stop();
    });
    this.send = el("button", { type: "button", class: "iw-send", "aria-label": "Generate", title: "Generate (Enter)", onclick: () => this.submit() },
      icon("sparkle", "iw-send-go"), icon("stop", "iw-send-stop"));
    this.surprise = el("button", { type: "button", class: "iw-ghost-btn", title: "Fill in a random idea", onclick: () => this.surpriseMe() },
      icon("shuffle", "icon-sm"), el("span", { text: "Surprise me" }));
    this.estimate = el("span", { class: "iw-estimate" });
    this.clearBtn = el("button", { type: "button", class: "btn iw-ghost", title: "Remove every image from this chat", onclick: () => this.clearChat() }, el("span", { text: "Clear chat" }));
    this.panelBtn = el("button", {
      type: "button", class: "icon-btn iw-panel-btn", title: "Settings", "aria-label": "Settings", onclick: () => this.node.classList.toggle("is-panel-open"),
    }, icon("sliders"));

    this.node = el("div", { class: "iw" },
      el("header", { class: "iw-top" },
        this.menuButton(),
        el("button", { type: "button", class: "iw-back", "aria-label": "Back to the application", title: "Back to the application", onclick: () => this.onBack() }, icon("chevron", "icon-sm iw-back-icon")),
        el("span", { class: "iw-badge" }, appIcon(this.id, this.name)),
        el("div", { class: "iw-title" },
          el("span", { class: "iw-name", text: this.name }),
          el("span", { class: "iw-sub", text: "Preview · images are simulated in your browser" })),
        el("span", { class: "iw-spacer" }),
        this.clearBtn, this.panelBtn),
      el("div", { class: "iw-main" },
        el("section", { class: "iw-chat", "aria-label": "Chat" },
          this.thread.node,
          el("div", { class: "iw-dock" },
            el("div", { class: "iw-composer" }, this.input,
              el("div", { class: "iw-composer-row" }, this.surprise, el("span", { class: "iw-spacer" }), this.estimate, this.send)))),
        this.panel.node),
      this.lightbox.node);
    this.refreshEstimate();
    this.syncInput();
  }

  mount(parent) {
    parent.replaceChildren(this.node);
    this.thread.render();
    this.thread.scrollToEnd(false);
    this.input.focus({ preventScroll: true });
  }

  destroy() {
    clearTimeout(this.saveTimer);
    clearTimeout(this.confirmTimer);
    this.abort?.abort();
    this.draft.save();
  }

  /* ---------- compositor ---------- */

  syncInput() {
    this.input.style.height = "auto";
    this.input.style.height = `${Math.min(this.input.scrollHeight, INPUT_MAX)}px`;
    this.send.disabled = !this.running && !this.input.value.trim();
  }

  fill(text) {
    this.input.value = text;
    this.syncInput();
    this.input.focus();
  }

  surpriseMe() {
    const options = SUGGESTIONS.filter((text) => text !== this.input.value);
    this.fill(options[Math.floor(Math.random() * options.length)]);
  }

  refreshEstimate() {
    const { config } = this.draft;
    const plan = estimate(config);
    const style = styleById(config.style);
    this.estimate.textContent = `${config.count} × ${plan.width}×${plan.height}${style.id === "none" ? "" : ` · ${style.name}`} · ~${Math.round(plan.seconds)} s · ~${money(plan.cost)}`;
  }

  changed() {
    this.refreshEstimate();
    this.scheduleSave();
  }

  scheduleSave() {
    clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => this.draft.save(), SAVE_DELAY);
  }

  setRunning(value) {
    this.running = value;
    this.send.classList.toggle("is-running", value);
    this.send.setAttribute("aria-label", value ? "Stop" : "Generate");
    this.send.title = value ? "Stop (Esc)" : "Generate (Enter)";
    this.syncInput();
  }

  /* ---------- geração ---------- */

  submit() {
    if (this.running) return this.stop();
    const prompt = this.input.value.trim();
    if (!prompt) return;
    this.input.value = "";
    this.syncInput();
    this.generate({ prompt });
  }

  stop() {
    this.abort?.abort();
  }

  /** Pede imagens: acrescenta a mensagem, mostra o "gerando" e, ao terminar, a resposta com as imagens. */
  async generate({ prompt, display = prompt, config = { ...this.draft.config }, seedBase = null, variationOf = null }) {
    if (this.running) {
      this.notify("Wait for the current image, or stop it first.");
      return;
    }
    this.setRunning(true);
    this.abort = new AbortController();
    this.draft.add({ role: "user", text: display });
    this.thread.render();
    const pending = this.thread.showPending({ count: config.count, ...estimate(config) });
    try {
      const result = await simulateGeneration({ prompt, config, seedBase, variationOf }, {
        signal: this.abort.signal, onPhase: pending.phase, onProgress: pending.progress,
      });
      pending.remove();
      this.draft.add({ role: "assistant", prompt, config: { ...config }, fresh: true, ...result });
      this.thread.render();
    } catch (error) {
      pending.remove();
      if (error.name === "AbortError") this.draft.add({ role: "note", text: "Generation stopped." });
      else {
        log.error("geração falhou", error);
        this.draft.add({ role: "note", text: "Something went wrong while creating the image. Try again." });
      }
      this.thread.render();
    } finally {
      this.abort = null;
      this.setRunning(false);
      this.draft.save();
      this.thread.scrollToEnd();
    }
  }

  /** Variações de uma imagem: mesma ideia, mesmo tamanho e estilo, sementes novas. */
  vary({ image, message }) {
    this.generate({
      prompt: message.prompt, display: `Variations of “${shorten(message.prompt)}”`, variationOf: image.id, seedBase: image.seed + 1,
      config: { ...this.draft.config, ...pickLook(message.config) },
    });
  }

  regenerate(message) {
    this.generate({ prompt: message.prompt, config: { ...message.config, randomSeed: true } });
  }

  /** Volta a configuração (e o texto) para o que valia naquela imagem. */
  reuse({ message }) {
    Object.assign(this.draft.config, pickLook(message.config), { randomSeed: true });
    this.panel.draw();
    this.changed();
    this.fill(message.prompt);
    this.notify("Settings and prompt loaded from that image.");
  }

  /* ---------- ações nas imagens ---------- */

  async download({ image, message }) {
    try {
      const label = await downloadImage(message, image, this.draft.config.format);
      this.notify(`Saved ${image.width}×${image.height} ${label}.`);
    } catch (error) {
      log.error("download falhou", error);
      this.notify("Couldn't save the image.");
    }
  }

  async copy(text) {
    try {
      await navigator.clipboard.writeText(text);
      this.notify("Prompt copied.");
    } catch (error) {
      log.error("cópia falhou", error);
      this.notify("Couldn't copy the prompt.");
    }
  }

  removeImage({ image, message }) {
    this.draft.removeImage(message.id, image.id);
    this.thread.render();
    this.draft.save();
  }

  removeMessage(message) {
    const index = this.draft.messages.indexOf(message);
    if (this.draft.messages[index - 1]?.role === "user") this.draft.remove(this.draft.messages[index - 1].id);
    this.draft.remove(message.id);
    this.thread.render();
    this.draft.save();
  }

  /** Limpar tudo pede um segundo clique (o botão avisa) para ninguém perder a conversa sem querer. */
  clearChat() {
    if (!this.draft.messages.length) return;
    if (this.running) return this.notify("Stop the current image before clearing the chat.");
    const label = this.clearBtn.firstChild;
    if (this.clearBtn.dataset.confirm !== "1") {
      this.clearBtn.dataset.confirm = "1";
      label.textContent = "Click again to clear";
      this.confirmTimer = setTimeout(() => this.resetClear(), CONFIRM_MS);
      return;
    }
    this.resetClear();
    this.draft.clear();
    this.thread.render();
    this.draft.save();
    this.notify("Chat cleared.");
  }

  resetClear() {
    clearTimeout(this.confirmTimer);
    delete this.clearBtn.dataset.confirm;
    this.clearBtn.firstChild.textContent = "Clear chat";
  }
}
