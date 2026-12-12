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
import { AgentPicker } from "./views/agents.js";
import { Composer } from "./views/composer.js";
import { ConversationView, greeting } from "./views/conversation.js";
import { FilePanel } from "./views/files/panel.js";
import { ApplicationsView } from "./views/applications.js";
import { KnowledgeSelection } from "../knowledge/selection.js";
import { KnowledgeStore } from "../knowledge/store.js";
import { KnowledgeView } from "../knowledge/view.js";
import { BlogView } from "../blog/view.js";
import { SearchDialog } from "./views/search.js";
import { SettingsView } from "./views/settings/view.js";
import { Sidebar, folderNames, sessionItems } from "./views/sidebar.js";
import { WelcomeDialog } from "./views/welcome.js";

const log = logger("app");
const BUSY_MESSAGE = "A response is in progress: wait for it to finish.";
const BRAND = "Alighiero";
const SETTINGS_ROUTE = /^#settings(?:\/([a-z]+))?$/;
const APPLICATIONS_ROUTE = /^#applications(?:\/([\w-]+)(?:\/(run))?)?$/;
const KNOWLEDGE_ROUTE = /^#knowledge(?:\/([\w-]+))?$/;
const BLOG_ROUTE = /^#blog(?:\/([\w\/-]+))?$/;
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
      folders: () => folderNames(this.store.state.sessions),
      onMove: (ids, folder) => this.moveToFolder(ids, folder),
      onNewFolder: (ids) => this.newFolder(ids),
      onRenameFolder: (name, ids) => this.renameFolder(name, ids),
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
    this.knowledgeStore = new KnowledgeStore(this.api);
    this.picked = new KnowledgeSelection(this.prefs, this.knowledgeStore);
    this.composer = new Composer({
      menu: this.menu, prefs: this.prefs,
      knowledge: {
        load: () => this.knowledgeStore.refresh(),
        list: () => this.knowledgeStore.list(),
        selected: () => this.picked.ids(),
        chosen: () => this.picked.bases(),
        toggle: (id) => this.picked.toggle(id),
        manage: () => this.openKnowledge(),
      },
      onSubmit: (text) => this.turns.send(text),
      onStop: () => this.turns.stop(),
      onModel: (spec) => this.changeModel(spec),
      transcribe: (blob) => this.api.transcribe(blob),
      onNotice: (message) => this.toast.show(message),
    });
    this.turns = new TurnController({
      api: this.api, store: this.store, conversation: this.conversation, composer: this.composer, toast: this.toast,
      instructions: () => this.prefs.get("instructions", "").trim(),
      knowledgeBases: () => this.picked.ids(),
      onSettled: (result) => this.onTurnSettled(result),
    });
    this.welcome = new WelcomeDialog({ node: byId("welcomeDialog"), onStart: () => this.composer.focus() });
    this.search = new SearchDialog({ onSelect: (id) => this.openSession(id) });
    this.sidebar = new Sidebar({
      menu: this.menu, prefs: this.prefs,
      actions: {
        ...this.sessionActions,
        onNew: () => this.newChat(),
        onSelect: (id) => this.openSession(id),
        onSearch: () => this.search.open(this.store.state.sessions),
        onApplications: () => this.openApplications(),
        onKnowledge: () => this.openKnowledge(),
        onBlog: () => this.openBlog(),
      },
    });
    this.applications = new ApplicationsView({
      onOpen: (id) => this.openApplications(id),
      onRun: (id) => this.openApplications(`${id}/run`),
      onNotice: (message) => this.toast.show(message),
      serviceFor: (id) => ({
        options: () => this.api.applicationOptions(id),
        run: (body) => this.api.runApplication(id, body),
      }),
      onMenu: () => byId("app").classList.add("side-open"),
    });
    this.knowledge = new KnowledgeView({
      store: this.knowledgeStore,
      onOpen: (id) => this.openKnowledge(id),
      onAsk: (id, question) => this.askKnowledge(id, question),
      onNotice: (message) => this.toast.show(message),
      confirm: (options) => this.dialog.confirm(options),
      menu: this.menu,
      onMenu: () => byId("app").classList.add("side-open"),
    });
    this.blog = new BlogView({
      onNavigate: (route) => this.openBlog(route),
      onNotice: (message) => this.toast.show(message),
      confirm: (options) => this.dialog.confirm(options),
      menu: this.menu,
      loadImages: () => this.api.images(),
      onMenu: () => byId("app").classList.add("side-open"),
    });
    this.settings = new SettingsView({
      context: this.settingsContext(),
      onSelect: (section) => this.openSettings(section, { replace: true }),
      onClose: () => this.closeSettings(),
    });
    this.agents = new AgentPicker({
      api: this.api, isBusy: () => this.store.busy, onUse: (id) => this.switchAgent(id),
    });
    this.store.subscribe((state, busy) => this.render(state, busy));
    this.knowledgeStore.subscribe(() => this.composer.renderPicked());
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
    } else if (key === "b" && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      this.sidebar.toggle();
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
    this.knowledgeStore.refresh().catch((error) => log.error("bases non caricate", error));
    try {
      const [state] = await Promise.all([this.api.state(), this.agents.load()]);
      this.store.replace(state);
      await this.restoreAgent();
      this.applications.setCatalog(await catalog);
      this.showSession();
      this.route();
      if (!this.settings.isOpen) this.composer.focus();
      this.welcome.showOnEntry();
    } catch (error) {
      log.error("backend non raggiungibile", error);
      byId("greetingText").textContent = "Backend unreachable";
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
    this.agents.setCurrent(state.agent);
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
    if (this.settings.isOpen) page = "Settings";
    else if (this.applications.isOpen) page = "Applications";
    else if (this.knowledge.isOpen) page = "Knowledge";
    else if (this.blog.isOpen) page = "Blog";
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
    const knowledge = location.hash.match(KNOWLEDGE_ROUTE);
    const blog = location.hash.match(BLOG_ROUTE);
    if (match || apps || knowledge || blog) {
      this.menu.close();
      this.sidebar.closeDrawer();
      this.files.close();
    }
    if (match) this.settings.open(match[1]);
    else this.settings.close();
    if (apps && !match) this.applications.open(apps[1] ?? "", apps[2] === "run");
    else this.applications.close();
    if (knowledge && !match) this.knowledge.open(knowledge[1] ?? "");
    else this.knowledge.close();
    if (blog && !match) this.blog.open(blog[1] ?? "");
    else this.blog.close();
    this.sidebar.setApplicationsActive(this.applications.isOpen);
    this.sidebar.setKnowledgeActive(this.knowledge.isOpen);
    this.sidebar.setBlogActive(this.blog.isOpen);
    this.renderTitle();
  }

  openApplications(id = "") {
    history.pushState(null, "", id ? `#applications/${id}` : "#applications");
    this.route();
  }

  leaveApplications() {
    if (!this.applications.isOpen) return;
    history.replaceState(null, "", location.pathname + location.search);
    this.route();
  }

  openKnowledge(id = "") {
    history.pushState(null, "", id ? `#knowledge/${id}` : "#knowledge");
    this.route();
  }

  leaveKnowledge() {
    if (!this.knowledge.isOpen) return;
    history.replaceState(null, "", location.pathname + location.search);
    this.route();
  }

  openBlog(route = "") {
    history.pushState(null, "", route ? `#blog/${route}` : "#blog");
    this.route();
  }

  leaveBlog() {
    if (!this.blog.isOpen) return;
    history.replaceState(null, "", location.pathname + location.search);
    this.route();
  }

  openSettings(section = "general", { replace = false } = {}) {
    const hash = `#settings/${section}`;
    // Guarda de onde veio (Applications, Knowledge...) para voltar ao fechar; trocar de seção não sobrescreve.
    if (!SETTINGS_ROUTE.test(location.hash)) this.settingsReturnHash = location.hash;
    if (replace) history.replaceState(null, "", hash);
    else history.pushState(null, "", hash);
    this.route();
  }

  closeSettings() {
    if (!this.settings.isOpen) return;
    const back = this.settingsReturnHash || "";
    this.settingsReturnHash = "";
    history.replaceState(null, "", location.pathname + location.search + back);
    this.route();
    if (!back) {
      this.conversation.toBottom();
      this.composer.focus();
    }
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
    this.leaveKnowledge();
    this.leaveBlog();
    if (!this.guard()) return;
    if (await this.mutate(() => this.api.newSession(), { redraw: true })) this.composer.focus();
  }

  async askKnowledge(id, question) {
    if (!this.picked.ids().includes(id)) this.picked.toggle(id);
    await this.newChat();
    this.composer.renderPicked();
    if (question) this.composer.fill(question);
  }

  async openSession(id) {
    this.closeSettings();
    this.leaveApplications();
    this.leaveKnowledge();
    this.leaveBlog();
    if (id === this.store.state.session || !this.guard()) return;
    await this.mutate(() => this.api.resume(id), { redraw: true });
  }

  async rename(session) {
    const name = sessionName(session);
    const title = await this.dialog.prompt({ title: "Rename chat", value: name });
    if (title === null || title === name) return;
    await this.mutate(() => this.api.rename(session.id, title));
  }

  async moveToFolder(ids, folder) {
    const done = await this.mutate(() => this.api.setFolder(ids, folder));
    if (done && folder) this.sidebar.openFolder(folder);
  }

  async newFolder(ids) {
    const name = await this.dialog.prompt({ title: "New folder", okLabel: "Create" });
    if (name) await this.moveToFolder(ids, name);
  }

  async renameFolder(name, ids) {
    const next = await this.dialog.prompt({ title: "Rename folder", value: name });
    if (next && next !== name) await this.moveToFolder(ids, next);
  }

  async remove(session) {
    if (!this.guard()) return;
    const name = sessionName(session);
    const short = name.length > 60 ? `${name.slice(0, 59)}…` : name;
    const confirmed = await this.dialog.confirm({
      title: "Delete this chat?", text: `“${short}” will also be deleted from the CLI. This can't be undone.`,
      okLabel: "Delete", danger: true,
    });
    if (!confirmed) return;
    const wasOpen = session.id === this.store.state.session;
    await this.mutate(() => this.api.remove(session.id), { redraw: wasOpen });
  }

  async removeAll() {
    if (!this.guard()) return;
    const count = this.store.state.sessions.length;
    const confirmed = await this.dialog.confirm({
      title: "Delete all chats?",
      text: `${count === 1 ? "1 conversation will be deleted" : `${count} conversations will be deleted`}, including from the CLI. This can't be undone.`,
      okLabel: "Delete all", danger: true,
    });
    if (confirmed && await this.mutate(() => this.api.removeAll(), { redraw: true })) this.toast.show("Conversations deleted.");
  }

  /** Switches the agent: the server opens a new, empty chat with it (each agent keeps its own chats). */
  async switchAgent(id) {
    if (id === this.store.state.agent) return true;
    if (!this.guard()) return false;
    this.closeSettings();
    this.leaveApplications();
    this.leaveKnowledge();
    this.leaveBlog();
    if (!await this.mutate(() => this.api.setAgent(id), { redraw: true })) return false;
    this.prefs.set("agent", id);
    this.toast.show(`Now using ${this.agents.entry(id).name}. Started a new chat.`);
    this.composer.focus();
    return true;
  }

  /** Brings back the agent chosen last time in this browser, when it still exists and differs from the server's. */
  async restoreAgent() {
    const saved = this.prefs.get("agent", "");
    if (!saved || saved === this.store.state.agent || !this.agents.catalog.some((agent) => agent.id === saved)) return;
    await this.mutate(() => this.api.setAgent(saved));
  }

  async changeModel(spec) {
    if (spec === this.store.state.model) return;
    if (!this.guard()) {
      this.settings.update(this.store.state, this.store.busy);
      return;
    }
    this.composer.setModelPending(true);
    if (await this.mutate(() => this.api.setModel(spec))) this.toast.show(`Model set: ${this.store.state.model}`);
    else this.settings.update(this.store.state, this.store.busy);
    this.composer.setModelPending(false);
  }

  openAccount() {
    this.menu.open(byId("accountBtn"), [
      { label: "Settings", hint: "Ctrl + ,", icon: "gear", onSelect: () => this.openSettings("general") },
      { label: "Appearance", icon: "palette", onSelect: () => this.openSettings("appearance") },
      { label: "Usage", icon: "chart", onSelect: () => this.openSettings("usage") },
    ]);
  }

  setPreference(key, value) {
    this.prefs.set(key, value);
    this.composer.applyPreferences();
  }

  async resetPreferences() {
    const confirmed = await this.dialog.confirm({
      title: "Reset preferences?",
      text: "Name, photo, instructions and appearance in this browser go back to their defaults. Your chats are kept.",
      okLabel: "Reset", danger: true,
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
    byId("accountName").textContent = name || "Your profile";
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
