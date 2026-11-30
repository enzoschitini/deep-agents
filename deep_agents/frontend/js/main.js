import { ApiClient } from "./core/api.js";
import { ProfilePhoto } from "./core/avatar.js";
import { logger } from "./core/log.js";
import { Prefs } from "./core/prefs.js";
import { Store, sessionName } from "./core/store.js";
import { THEMES, Theme } from "./core/theme.js";
import { TurnController } from "./turn_controller.js";
import { Dialog } from "./ui/dialog.js";
import { byId, el } from "./ui/dom.js";
import { Markdown } from "./ui/markdown.js";
import { Menu } from "./ui/menu.js";
import { Toast } from "./ui/toast.js";
import { Composer } from "./views/composer.js";
import { ConversationView, greeting } from "./views/conversation.js";
import { SearchDialog } from "./views/search.js";
import { Sidebar, sessionItems } from "./views/sidebar.js";

const log = logger("app");
const BUSY_MESSAGE = "C'è una risposta in corso: attendi che finisca.";
const BRAND = "Deep Agents";

/** Crea le parti dell'interfaccia e le collega: nessuna vista conosce le altre né chiama il server. */
class App {
  constructor() {
    this.api = new ApiClient();
    this.store = new Store();
    this.prefs = new Prefs();
    this.theme = new Theme(this.prefs);
    this.photo = new ProfilePhoto(this.prefs);
    this.photoInput = byId("photoInput");
    this.toast = new Toast();
    this.dialog = new Dialog();
    this.menu = new Menu(byId("menu"));
    this.titleButton = byId("titleBtn");
    this.sessionActions = {
      onStar: (session) => this.mutate(() => this.api.star(session.id, !session.starred)),
      onRename: (session) => this.rename(session),
      onDelete: (session) => this.remove(session),
    };
    this.conversation = new ConversationView({
      markdown: new Markdown(),
      onNotice: (message) => this.toast.show(message),
      onResend: (text) => this.turns.send(text, { replaceLast: true }),
    });
    this.composer = new Composer({
      menu: this.menu, prefs: this.prefs,
      onSubmit: (text) => this.turns.send(text),
      onStop: () => this.turns.stop(),
      onModel: (spec) => this.changeModel(spec),
    });
    this.turns = new TurnController({
      api: this.api, store: this.store, conversation: this.conversation, composer: this.composer, toast: this.toast,
      onSettled: ({ redraw }) => (redraw ? this.showSession() : this.renderTitle()),
    });
    this.search = new SearchDialog({ onSelect: (id) => this.openSession(id) });
    this.sidebar = new Sidebar({
      menu: this.menu, prefs: this.prefs,
      actions: {
        ...this.sessionActions,
        onNew: () => this.newChat(),
        onSelect: (id) => this.openSession(id),
        onSearch: () => this.search.open(this.store.state.sessions),
      },
    });
    this.store.subscribe((state, busy) => this.render(state, busy));
    this.bind();
  }

  bind() {
    this.titleButton.addEventListener("click", () => {
      const session = this.store.current();
      if (session) this.menu.open(this.titleButton, sessionItems(session, this.sessionActions));
    });
    byId("accountBtn").addEventListener("click", () => this.openAccount());
    this.photoInput.addEventListener("change", () => this.changePhoto());
    document.addEventListener("keydown", (event) => this.onShortcut(event));
  }

  onShortcut(event) {
    const command = event.ctrlKey || event.metaKey;
    if (event.key === "Escape") this.sidebar.closeDrawer();
    if (!command || byId("dialog").open) return;
    const key = event.key.toLowerCase();
    if (key === "k" && !event.shiftKey) {
      event.preventDefault();
      if (this.search.isOpen) this.search.close();
      else this.search.open(this.store.state.sessions);
    } else if (key === "o" && event.shiftKey) {
      event.preventDefault();
      this.newChat();
    }
  }

  async start() {
    this.showProfile();
    this.conversation.showHome(this.prefs.get("name", ""));
    this.composer.setView("home");
    try {
      this.store.replace(await this.api.state());
      this.showSession();
      this.composer.focus();
    } catch (error) {
      log.error("backend non raggiungibile", error);
      byId("greetingText").textContent = "Backend non raggiungibile";
      byId("offline").hidden = false;
      this.composer.setDisabled(true);
    }
  }

  render(state, busy) {
    this.sidebar.render(state);
    this.composer.setModels(state.model, state.models);
    this.composer.setBusy(busy);
    this.renderTitle();
  }

  renderTitle() {
    const session = this.store.current();
    const name = sessionName(session);
    this.titleButton.hidden = !session || byId("main").dataset.view !== "chat";
    byId("titleText").textContent = name;
    document.title = session ? `${name.slice(0, 60)} - ${BRAND}` : BRAND;
  }

  showSession() {
    const { messages } = this.store.state;
    if (messages.length) this.conversation.showMessages(messages);
    else this.conversation.showHome(this.prefs.get("name", ""));
    this.composer.setView(messages.length ? "chat" : "home");
    this.renderTitle();
  }

  guard() {
    if (!this.store.busy) return true;
    this.toast.show(BUSY_MESSAGE);
    return false;
  }

  async mutate(request, { redraw = false } = {}) {
    try {
      this.store.replace(await request());
      if (redraw) this.showSession();
      return true;
    } catch (error) {
      log.error("operazione fallita", error);
      this.toast.show(error.message);
      return false;
    }
  }

  async newChat() {
    if (!this.guard()) return;
    if (await this.mutate(() => this.api.newSession(), { redraw: true })) this.composer.focus();
  }

  async openSession(id) {
    if (id === this.store.state.session || !this.guard()) return;
    await this.mutate(() => this.api.resume(id), { redraw: true });
  }

  async rename(session) {
    const name = sessionName(session);
    const title = await this.dialog.prompt({ title: "Rinomina chat", value: name });
    if (title === null || title === name) return;
    await this.mutate(() => this.api.rename(session.id, title));
  }

  async remove(session) {
    if (!this.guard()) return;
    const name = sessionName(session);
    const short = name.length > 60 ? `${name.slice(0, 59)}…` : name;
    const confirmed = await this.dialog.confirm({
      title: "Eliminare la chat?", text: `«${short}» sarà eliminata anche dalla CLI. Non si può annullare.`,
      okLabel: "Elimina", danger: true,
    });
    if (!confirmed) return;
    const wasOpen = session.id === this.store.state.session;
    await this.mutate(() => this.api.remove(session.id), { redraw: wasOpen });
  }

  async removeAll() {
    if (!this.guard()) return;
    const count = this.store.state.sessions.length;
    const confirmed = await this.dialog.confirm({
      title: "Eliminare tutte le chat?",
      text: `${count === 1 ? "Verrà eliminata 1 conversazione" : `Verranno eliminate ${count} conversazioni`}, anche per la CLI. Non si può annullare.`,
      okLabel: "Elimina tutte", danger: true,
    });
    if (confirmed && await this.mutate(() => this.api.removeAll(), { redraw: true })) this.toast.show("Conversazioni eliminate.");
  }

  async changeModel(spec) {
    if (spec === this.store.state.model || !this.guard()) return;
    this.composer.setModelPending(true);
    if (await this.mutate(() => this.api.setModel(spec))) this.toast.show(`Modello impostato: ${this.store.state.model}`);
    this.composer.setModelPending(false);
  }

  openAccount() {
    const items = [
      { label: "Il tuo nome…", icon: "pencil", onSelect: () => this.askName() },
      { label: this.photo.get() ? "Cambia foto…" : "Foto del profilo…", icon: "image", onSelect: () => this.photoInput.click() },
    ];
    if (this.photo.get()) items.push({ label: "Rimuovi foto", icon: "x", onSelect: () => this.removePhoto() });
    items.push(
      { separator: true },
      { title: "Tema" },
      ...THEMES.map(([mode, label]) => ({ label, checked: this.theme.mode === mode, onSelect: () => this.theme.set(mode) })),
    );
    if (this.store.state.sessions.length) {
      items.push({ separator: true }, { label: "Elimina tutte le chat", icon: "trash", danger: true, onSelect: () => this.removeAll() });
    }
    this.menu.open(byId("accountBtn"), items);
  }

  async askName() {
    const name = await this.dialog.prompt({
      title: "Il tuo nome", text: "Serve solo per il saluto e resta in questo browser.", value: this.prefs.get("name", ""),
    });
    if (name === null) return;
    this.prefs.set("name", name);
    this.showProfile();
    if (byId("main").dataset.view === "home") byId("greetingText").textContent = greeting(name);
  }

  async changePhoto() {
    const [file] = this.photoInput.files;
    this.photoInput.value = "";
    if (!file) return;
    try {
      await this.photo.set(file);
      this.showProfile();
    } catch (error) {
      log.error("foto non impostata", error);
      this.toast.show(error.message);
    }
  }

  removePhoto() {
    this.photo.remove();
    this.showProfile();
  }

  showProfile() {
    const name = this.prefs.get("name", "");
    const photo = this.photo.get();
    byId("accountName").textContent = name || "Impostazioni";
    byId("accountBadge").replaceChildren(photo ? el("img", { src: photo, alt: "" }) : (name || BRAND).slice(0, 1).toUpperCase());
  }
}

try {
  new App().start().catch((error) => log.error("avvio fallito", error));
} catch (error) {
  log.error("interfaccia non creata", error);
}
