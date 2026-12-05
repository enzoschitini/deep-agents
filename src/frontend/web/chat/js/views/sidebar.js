import { logger } from "../core/log.js";
import { sessionName } from "../core/store.js";
import { byId, el, iconButton } from "../ui/dom.js";

const log = logger("sidebar");
const NARROW = "(max-width: 820px)";

export function sessionItems(session, { onStar, onRename, onDelete }) {
  return [
    { label: session.starred ? "Unpin" : "Pin", icon: "pin", onSelect: () => onStar(session) },
    { label: "Rename", icon: "pencil", onSelect: () => onRename(session) },
    { separator: true },
    { label: "Delete", icon: "trash", danger: true, onSelect: () => onDelete(session) },
  ];
}

/** Barra laterale: conversazioni fissate e recenti, rail quando è chiusa, cassetto sugli schermi stretti. */
export class Sidebar {
  constructor({ menu, prefs, actions }) {
    Object.assign(this, { menu, prefs, actions });
    this.app = byId("app");
    this.history = byId("history");
    this.toggleButton = byId("toggleSide");
    this.narrow = window.matchMedia(NARROW);
    this.toggleButton.addEventListener("click", () => this.toggle());
    byId("openSide").addEventListener("click", () => this.app.classList.add("side-open"));
    byId("scrim").addEventListener("click", () => this.closeDrawer());
    byId("newChat").addEventListener("click", () => { this.closeDrawer(); actions.onNew(); });
    byId("searchBtn").addEventListener("click", () => { this.closeDrawer(); actions.onSearch(); });
    this.applicationsButton = byId("appsBtn");
    this.applicationsButton.addEventListener("click", () => { this.closeDrawer(); actions.onApplications(); });
    this.knowledgeButton = byId("knowledgeBtn");
    this.knowledgeButton.addEventListener("click", () => { this.closeDrawer(); actions.onKnowledge(); });
    this.blogButton = byId("blogBtn");
    this.blogButton.addEventListener("click", () => { this.closeDrawer(); actions.onBlog(); });
    this.history.addEventListener("scroll", () => menu.close(), { passive: true });
    this.narrow.addEventListener("change", () => this.closeDrawer());
    this.setCollapsed(prefs.get("sidebarClosed", false));
  }

  toggle() {
    if (this.narrow.matches) return this.closeDrawer();
    this.setCollapsed(!this.app.classList.contains("collapsed"));
  }

  setCollapsed(collapsed) {
    this.app.classList.toggle("collapsed", collapsed);
    this.prefs.set("sidebarClosed", collapsed);
    const label = collapsed ? "Show sidebar" : "Close sidebar";
    this.toggleButton.setAttribute("aria-label", label);
    this.toggleButton.title = label;
  }

  setApplicationsActive(active) {
    if (active) this.applicationsButton.setAttribute("aria-current", "page");
    else this.applicationsButton.removeAttribute("aria-current");
  }

  setKnowledgeActive(active) {
    if (active) this.knowledgeButton.setAttribute("aria-current", "page");
    else this.knowledgeButton.removeAttribute("aria-current");
  }

  setBlogActive(active) {
    if (active) this.blogButton.setAttribute("aria-current", "page");
    else this.blogButton.removeAttribute("aria-current");
  }

  closeDrawer() {
    this.app.classList.remove("side-open");
  }

  render({ sessions, session: current }) {
    try {
      const starred = sessions.filter((item) => item.starred);
      const recent = sessions.filter((item) => !item.starred);
      const nodes = [
        ...this.section("Pinned", starred, current),
        ...this.section("Recent", recent, current),
      ];
      this.history.replaceChildren(...(nodes.length ? nodes : [el("p", { class: "side-empty", text: "No conversations" })]));
    } catch (error) {
      log.error("elenco non disegnato", error);
    }
  }

  section(title, sessions, current) {
    if (!sessions.length) return [];
    return [el("h2", { class: "side-heading", text: title }), ...sessions.map((item) => this.row(item, current))];
  }

  row(session, current) {
    const name = sessionName(session);
    const row = el("div", { class: session.id === current ? "chat-row current" : "chat-row" });
    const link = el("button", {
      type: "button", class: "chat-link", text: name, title: name,
      "aria-current": session.id === current ? "page" : undefined,
      onclick: () => { this.closeDrawer(); this.actions.onSelect(session.id); },
    });
    const open = (anchor) => {
      row.classList.add("menu-open");
      this.menu.open(anchor, sessionItems(session, this.actions), { onClose: () => row.classList.remove("menu-open") });
    };
    const more = iconButton("dots", `More options for ${name}`, "icon-btn chat-more", () => open(more));
    more.setAttribute("aria-haspopup", "menu");
    row.addEventListener("contextmenu", (event) => {
      event.preventDefault();
      this.menu.close();
      open({ x: event.clientX, y: event.clientY });
    });
    row.append(link, more);
    return row;
  }
}
