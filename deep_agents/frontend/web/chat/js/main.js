import { ApiClient } from "./core/api.js";
import { ProfilePhoto } from "./core/avatar.js";
import { isSendKey } from "./core/keys.js";
import { logger } from "./core/log.js";
import { Prefs } from "./core/prefs.js";
import { Store, sessionName } from "./core/store.js";
import { Appearance } from "./core/theme.js";
import { TurnController } from "./turn_controller.js";
import { Dialog } from "./ui/dialog.js";
import { byId, el } from "./ui/dom.js";
import { Markdown } from "./ui/markdown.js";
import { Menu } from "./ui/menu.js";
import { Toast } from "./ui/toast.js";
import { Composer } from "./views/composer.js";
import { ConversationView, greeting } from "./views/conversation.js";
import { FilePanel } from "./views/files/panel.js";
import { ApplicationsView } from "./views/applications.js";
import { SearchDialog } from "./views/search.js";
import { SettingsView } from "./views/settings/view.js";
import { Sidebar, sessionItems } from "./views/sidebar.js";

const log = logger("app");
const BUSY_MESSAGE = "C'è una risposta in corso: attendi che finisca.";
const BRAND = "Deep Agents";
const SETTINGS_ROUTE = /^#impostazioni(?:\/([a-z]+))?$/;
const APPLICATIONS_ROUTE = /^#applicazioni(?:\/([\w-]+)(?:\/(esegui))?)?$/;
const SIDE_BY_SIDE = "(min-width: 1100px)";

/** Crea le parti dell'interfaccia e le collega: nessuna vista conosce le altre né chiama il server. */
class App {
  constructor() {
    this.api = new ApiClient();
    this.store = new Store();
    this.prefs = new Prefs();
    this.appearance = new Appearance(this.prefs);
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
    const markdown = new Markdown();
    this.files = new FilePanel({ api: this.api, sanitize: (html) => markdown.sanitize(html) });
    this.conversation = new ConversationView({
      markdown,
      onOpenFile: (file) => this.files.open(file),
      onNotice: (message) => this.toast.show(message),
      onResend: (text) => this.turns.send(text, { replaceLast: true }),
      isSendKey: (event) => isSendKey(event, this.prefs.get("enterSends", true)),
    });
    this.composer = new Composer({
      menu: this.menu, prefs: this.prefs,
      onSubmit: (text) => this.turns.send(text),
      onStop: () => this.turns.stop(),
      onModel: (spec) => this.changeModel(spec),
    });
    this.turns = new TurnController({
      api: this.api, store: this.store, conversation: this.conversation, composer: this.composer, toast: this.toast,
      instructions: () => this.prefs.get("instructions", "").trim(),
      onSettled: (result) => this.onTurnSettled(result),
    });
    this.search = new SearchDialog({ onSelect: (id) => this.openSession(id) });
    this.sidebar = new Sidebar({
      menu: this.menu, prefs: this.prefs,
      actions: {
        ...this.sessionActions,
        onNew: () => this.newChat(),
        onSelect: (id) => this.openSession(id),
        onSearch: () => this.search.open(this.store.state.sessions),
        onApplications: () => this.openApplications(),
      },
    });
    this.applications = new ApplicationsView({
      onOpen: (id) => this.openApplications(id),
      onRun: (id) => this.openApplications(`${id}/esegui`),
      onNotice: (message) => this.toast.show(message),
      serviceFor: (id) => ({
        options: () => this.api.applicationOptions(id),
        run: (body) => this.api.runApplication(id, body),
      }),
      onMenu: () => byId("app").classList.add("side-open"),
    });
    this.settings = new SettingsView({
      context: this.settingsContext(),
      onSelect: (section) => this.openSettings(section, { replace: true }),
      onClose: () => this.closeSettings(),
    });
    this.store.subscribe((state, busy) => this.render(state, busy));
    this.bind();
  }

  settingsContext() {
    return {
      prefs: this.prefs, store: this.store, photo: this.photo, appearance: this.appearance,
      actions: {
        pickPhoto: () => this.photoInput.click(),
        removePhoto: () => this.removePhoto(),
        profileChanged: () => this.showProfile(),
        setPreference: (key, value) => this.setPreference(key, value),
        changeModel: (spec) => this.changeModel(spec),
        removeAll: () => this.removeAll(),
        resetPreferences: () => this.resetPreferences(),
        loadUsage: (period) => this.api.usage(period),
      },
    };
  }

  bind() {
    this.titleButton.addEventListener("click", () => {
      const session = this.store.current();
      if (session) this.menu.open(this.titleButton, sessionItems(session, this.sessionActions));
    });
    byId("accountBtn").addEventListener("click", () => this.openAccount());
    byId("settingsSide").addEventListener("click", () => byId("app").classList.add("side-open"));
    this.photoInput.addEventListener("change", () => this.changePhoto());
    document.addEventListener("keydown", (event) => this.onShortcut(event));
    window.addEventListener("hashchange", () => this.route());
  }

  onShortcut(event) {
    const dialogOpen = Boolean(document.querySelector("dialog[open]"));
    if (event.key === "Escape") {
      this.sidebar.closeDrawer();
      if (this.settings.isOpen && !event.defaultPrevented && !dialogOpen) this.closeSettings();
      else if (!event.defaultPrevented && !dialogOpen) this.files.close();
    }
    if (!(event.ctrlKey || event.metaKey) || byId("dialog").open) return;
    const key = event.key.toLowerCase();
    if (key === "k" && !event.shiftKey) {
      event.preventDefault();
      if (this.search.isOpen) this.search.close();
      else this.search.open(this.store.state.sessions);
    } else if (key === "o" && event.shiftKey) {
      event.preventDefault();
      this.newChat();
    } else if (key === ",") {
      event.preventDefault();
      this.openSettings();
    }
  }

  async start() {
    this.showProfile();
    this.conversation.showHome(this.greetingName());
    this.composer.setView("home");
    const catalog = this.loadApplications();
    try {
      this.store.replace(await this.api.state());
      this.applications.setCatalog(await catalog);
      this.showSession();
      this.route();
      if (!this.settings.isOpen) this.composer.focus();
    } catch (error) {
      log.error("backend non raggiungibile", error);
      byId("greetingText").textContent = "Backend non raggiungibile";
      byId("offline").hidden = false;
      this.composer.setDisabled(true);
    }
  }

  async loadApplications() {
    try {
      return await this.api.applications();
    } catch (error) {
      log.error("applicazioni non caricate", error);
      return null;
    }
  }

  render(state, busy) {
    this.sidebar.render(state);
    this.composer.setModels(state.model, state.models);
    this.composer.setSuggestions(state.suggestions);
    this.composer.setBusy(busy);
    this.settings.update(state, busy);
    this.renderTitle();
  }

  renderTitle() {
    const session = this.store.current();
    const name = sessionName(session);
    this.titleButton.hidden = !session || byId("main").dataset.view !== "chat";
    byId("titleText").textContent = name;
    let page = name.slice(0, 60);
    if (this.settings.isOpen) page = "Impostazioni";
    else if (this.applications.isOpen) page = "Applicazioni";
    document.title = page ? `${page} - ${BRAND}` : BRAND;
  }

  onTurnSettled({ redraw, files }) {
    if (redraw) {
      this.showSession();
      return;
    }
    this.renderTitle();
    if (files?.length && !this.settings.isOpen && window.matchMedia(SIDE_BY_SIDE).matches) this.files.open(files.at(-1));
  }

  showSession() {
    this.files.close();
    const { messages } = this.store.state;
    if (messages.length) this.conversation.showMessages(messages);
    else this.conversation.showHome(this.greetingName());
    this.composer.setView(messages.length ? "chat" : "home");
    this.renderTitle();
  }

  route() {
    const match = location.hash.match(SETTINGS_ROUTE);
    const apps = location.hash.match(APPLICATIONS_ROUTE);
    if (match || apps) {
      this.menu.close();
      this.sidebar.closeDrawer();
      this.files.close();
    }
    if (match) this.settings.open(match[1]);
    else this.settings.close();
    if (apps && !match) this.applications.open(apps[1] ?? "", apps[2] === "esegui");
    else this.applications.close();
    this.sidebar.setApplicationsActive(this.applications.isOpen);
    this.renderTitle();
  }

  openApplications(id = "") {
    history.pushState(null, "", id ? `#applicazioni/${id}` : "#applicazioni");
    this.route();
  }

  leaveApplications() {
    if (!this.applications.isOpen) return;
    history.replaceState(null, "", location.pathname + location.search);
    this.route();
  }

  openSettings(section = "generale", { replace = false } = {}) {
    const hash = `#impostazioni/${section}`;
    if (replace) history.replaceState(null, "", hash);
    else history.pushState(null, "", hash);
    this.route();
  }

  closeSettings() {
    if (!this.settings.isOpen) return;
    history.replaceState(null, "", location.pathname + location.search);
    this.route();
    this.conversation.toBottom();
    this.composer.focus();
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
    this.closeSettings();
    this.leaveApplications();
    if (!this.guard()) return;
    if (await this.mutate(() => this.api.newSession(), { redraw: true })) this.composer.focus();
  }

  async openSession(id) {
    this.closeSettings();
    this.leaveApplications();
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
    if (spec === this.store.state.model) return;
    if (!this.guard()) {
      this.settings.update(this.store.state, this.store.busy);
      return;
    }
    this.composer.setModelPending(true);
    if (await this.mutate(() => this.api.setModel(spec))) this.toast.show(`Modello impostato: ${this.store.state.model}`);
    else this.settings.update(this.store.state, this.store.busy);
    this.composer.setModelPending(false);
  }

  openAccount() {
    this.menu.open(byId("accountBtn"), [
      { label: "Impostazioni", hint: "Ctrl + ,", icon: "gear", onSelect: () => this.openSettings("generale") },
      { label: "Aspetto", icon: "palette", onSelect: () => this.openSettings("aspetto") },
      { label: "Utilizzo", icon: "chart", onSelect: () => this.openSettings("utilizzo") },
    ]);
  }

  setPreference(key, value) {
    this.prefs.set(key, value);
    this.composer.applyPreferences();
  }

  async resetPreferences() {
    const confirmed = await this.dialog.confirm({
      title: "Ripristinare le preferenze?",
      text: "Nome, foto, istruzioni e aspetto di questo browser tornano ai valori iniziali. Le chat restano.",
      okLabel: "Ripristina", danger: true,
    });
    if (!confirmed) return;
    this.prefs.clear();
    location.reload();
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

  greetingName() {
    return this.prefs.get("nickname", "") || this.prefs.get("name", "");
  }

  showProfile() {
    const name = this.prefs.get("name", "");
    const photo = this.photo.get();
    byId("accountName").textContent = name || "Il tuo profilo";
    byId("accountBadge").replaceChildren(photo ? el("img", { src: photo, alt: "" }) : (name || BRAND).slice(0, 1).toUpperCase());
    if (byId("main").dataset.view === "home") byId("greetingText").textContent = greeting(this.greetingName());
    this.settings.profileChanged();
  }
}

try {
  new App().start().catch((error) => log.error("avvio fallito", error));
} catch (error) {
  log.error("interfaccia non creata", error);
}
