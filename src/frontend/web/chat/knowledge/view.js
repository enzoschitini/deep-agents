import { bytes } from "../js/core/format.js";
import { logger } from "../js/core/log.js";
import { byId, el, icon, iconButton } from "../js/ui/dom.js";
import { baseBadge, dateOf, fileList, filesLabel, uploader } from "./files.js";
import { KnowledgeStore, summary } from "./store.js";

const log = logger("knowledge");

const TITLE = "Knowledge";
const NEW = "new";
const NAME_MAX = 80;
const DESCRIPTION_MAX = 300;

/**
 * Página do Knowledge: lista de bases, criação e gestão de uma base. Só front-end: os dados vêm do `KnowledgeStore`
 * (localStorage) e o processamento dos arquivos é simulado. `onOpen(id)` muda o endereço: quem faz isso é o App.
 */
export class KnowledgeView {
  constructor({ onOpen, onMenu, onNotice, confirm, menu, store = new KnowledgeStore() }) {
    Object.assign(this, { onOpen, onMenu, onNotice, confirm, menu, store });
    this.main = byId("main");
    this.node = byId("knowledge");
    this.current = null;
    this.draft = null;
    this.editing = false;
    this.refresh = null;
    this.store.processor.subscribe(() => this.refresh?.());
  }

  get isOpen() {
    return this.current !== null;
  }

  open(id = "") {
    if (this.current === NEW && id !== NEW) this.discardDraft();
    if (this.current !== id) this.editing = false;
    this.current = id;
    this.main.dataset.panel = "knowledge";
    this.node.hidden = false;
    this.draw();
    this.node.scrollTop = 0;
  }

  close() {
    if (!this.isOpen) return;
    if (this.current === NEW) this.discardDraft();
    this.current = null;
    this.editing = false;
    this.refresh = null;
    if (this.main.dataset.panel === "knowledge") delete this.main.dataset.panel;
    this.node.hidden = true;
    this.node.replaceChildren();
  }

  discardDraft() {
    for (const entry of this.draft?.files ?? []) this.store.processor.forget(entry);
    this.draft = null;
  }

  draw() {
    try {
      this.refresh = null;
      const base = this.store.get(this.current);
      let page;
      if (!this.current) page = this.list();
      else if (this.current === NEW) page = this.create();
      else if (base) page = this.detail(base);
      else page = this.notice("Knowledge base not found", "This knowledge base does not exist or was deleted.");
      this.node.replaceChildren(el("div", { class: "kb-page" }, page));
    } catch (error) {
      log.error("página do knowledge não desenhada", this.current, error);
    }
  }

  menuButton() {
    return el("button", {
      type: "button", class: "icon-btn only-narrow", "aria-label": "Show sidebar", title: "Show sidebar",
      onclick: () => this.onMenu(),
    }, icon("panel"));
  }

  backLink() {
    return el("button", { type: "button", class: "kb-back", onclick: () => this.onOpen("") },
      icon("chevron", "icon-sm kb-back-icon"), el("span", { text: TITLE }));
  }

  notice(title, text) {
    return el("div", {},
      el("header", { class: "kb-header" }, this.menuButton(), this.backLink()),
      el("div", { class: "kb-notice" }, el("h2", { text: title }), el("p", { text })));
  }

  /* ───────────── Lista ───────────── */

  list() {
    const results = el("div", { class: "kb-results" });
    const fill = (query) => {
      const needle = query.trim().toLowerCase();
      const shown = this.store.list().filter((base) => `${base.name} ${base.description}`.toLowerCase().includes(needle));
      results.replaceChildren(...this.sections(shown, needle));
    };
    const search = el("input", {
      type: "search", class: "kb-search-input", placeholder: "Search", "aria-label": "Search knowledge bases",
      oninput: (event) => fill(event.target.value),
    });
    this.refresh = () => fill(search.value);
    fill("");
    return el("div", {},
      el("header", { class: "kb-header" }, this.menuButton(), el("h1", { text: TITLE })),
      el("div", { class: "kb-toolbar" },
        el("label", { class: "kb-search" }, icon("search", "icon-sm"), search),
        this.createButton()),
      results);
  }

  createButton() {
    return el("button", { type: "button", class: "btn btn-primary kb-create", onclick: () => this.onOpen(NEW) },
      icon("plus", "icon-sm"), el("span", { text: "Create base" }));
  }

  sections(bases, needle) {
    if (!bases.length && !needle) return [this.emptyState()];
    if (!bases.length) return [el("p", { class: "kb-empty", text: "No results" })];
    return [el("section", { class: "kb-section" },
      el("h2", { class: "kb-section-title", text: needle ? "Results" : "Your knowledge bases" }),
      el("div", { class: "kb-list" }, ...bases.map((base) => this.row(base))))];
  }

  emptyState() {
    return el("div", { class: "kb-notice" },
      el("h2", { text: "No knowledge bases yet" }),
      el("p", { text: "Create a base, give it a name and upload the documents it should know about." }),
      el("button", { type: "button", class: "btn btn-primary kb-create", onclick: () => this.onOpen(NEW) },
        icon("plus", "icon-sm"), el("span", { text: "Create your first base" })));
  }

  row(base) {
    const { count, total, pending } = summary(base);
    const state = pending ? `${pending} processing` : count ? "Ready" : "Empty";
    return el("button", { type: "button", class: "kb-row", onclick: () => this.onOpen(base.id) },
      baseBadge(base),
      el("span", { class: "kb-row-body" },
        el("span", { class: "kb-row-name", text: base.name }),
        base.description && el("span", { class: "kb-row-summary", text: base.description }),
        el("span", { class: "kb-row-meta", text: `${filesLabel(count)} · ${bytes(total)} · ${state} · Updated ${dateOf(base.updatedAt)}` })));
  }

  /* ───────────── Criar ───────────── */

  create() {
    const draft = this.draft ??= { name: "", description: "", files: [] };
    const error = el("p", { class: "kb-field-error", hidden: true });
    const name = el("input", {
      id: "kbName", type: "text", class: "set-input kb-input", maxlength: NAME_MAX, autocomplete: "off",
      placeholder: "e.g. Product documentation",
    });
    const description = el("textarea", {
      id: "kbDescription", class: "set-textarea kb-textarea", maxlength: DESCRIPTION_MAX, rows: 3,
      placeholder: "What is this base for? (optional)",
    });
    name.value = draft.name;
    description.value = draft.description;
    const submit = el("button", { type: "submit", class: "btn btn-primary", text: "Create base" });
    const count = el("span", { class: "kb-count" });
    const listBox = el("div", { class: "kb-files-list" });
    const sync = () => {
      count.textContent = draft.files.length ? filesLabel(draft.files.length) : "";
      listBox.replaceChildren(...(draft.files.length ? [fileList(draft.files, { onRemove: (entry) => this.removeDraftFile(entry, sync) })] : []));
    };
    const files = el("div", { class: "kb-files" },
      el("div", { class: "kb-files-head" }, el("h2", { class: "kb-block-title", text: "Files" }), count),
      uploader({
        existing: () => draft.files,
        onAdd: (entries) => {
          draft.files.push(...entries);
          for (const entry of entries) this.store.processor.track(entry);
          sync();
        },
      }),
      listBox);
    this.refresh = sync;
    name.addEventListener("input", () => { draft.name = name.value; submit.disabled = !name.value.trim(); error.hidden = true; });
    description.addEventListener("input", () => { draft.description = description.value; });
    submit.disabled = !name.value.trim();
    sync();

    const form = el("form", { class: "kb-form", novalidate: true, onsubmit: (event) => {
      event.preventDefault();
      this.submitDraft(draft, error, name);
    } },
    this.field("Name", "kbName", name, error),
    this.field("Description", "kbDescription", description),
    files,
    el("div", { class: "kb-actions" },
      el("button", { type: "button", class: "btn", text: "Cancel", onclick: () => this.onOpen("") }), submit));

    return el("div", {},
      el("header", { class: "kb-header" }, this.menuButton(), this.backLink()),
      el("div", { class: "kb-hero kb-hero-plain" }, el("div", { class: "kb-hero-text" },
        el("h1", { text: "Create knowledge base" }),
        el("p", { class: "kb-summary", text: "Name it, describe it and upload the files it should learn from." }))),
      form);
  }

  field(label, id, control, extra = null) {
    return el("div", { class: "kb-field" }, el("label", { class: "kb-label", for: id, text: label }), control, extra);
  }

  removeDraftFile(entry, sync) {
    this.store.processor.forget(entry);
    this.draft.files = this.draft.files.filter((item) => item !== entry);
    sync();
  }

  submitDraft(draft, error, nameInput) {
    const name = draft.name.trim();
    const taken = this.store.bases.some((base) => base.name.toLowerCase() === name.toLowerCase());
    if (!name || taken) {
      error.textContent = taken ? "A knowledge base with this name already exists." : "Give the base a name.";
      error.hidden = false;
      nameInput.focus();
      return;
    }
    const base = this.store.create({ name, description: draft.description, files: draft.files });
    this.draft = null;
    this.onNotice(`Knowledge base “${base.name}” created.`);
    this.onOpen(base.id);
  }

  /* ───────────── Gerenciar ───────────── */

  detail(base) {
    const uploadBox = uploader({
      existing: () => base.files,
      onAdd: (entries) => {
        this.store.addFiles(base.id, entries);
        this.onNotice(entries.length === 1 ? "File added." : `${entries.length} files added.`);
        this.draw();
      },
    });
    const listBox = el("div", { class: "kb-files-list" });
    const side = el("aside", { class: "kb-side" });
    const hero = el("div", { class: "kb-hero" });
    const fill = () => {
      const { count, total, pending } = summary(base);
      listBox.replaceChildren(fileList(base.files, { onRemove: (entry) => this.removeFile(base, entry) }));
      side.replaceChildren(...this.sideFacts(base, { count, total, pending }));
      if (!this.editing) hero.replaceChildren(...this.hero(base, uploadBox, { count, total, pending }));
    };
    this.refresh = fill;
    this.editing && hero.replaceChildren(...this.editForm(base));
    fill();
    return el("div", {},
      el("header", { class: "kb-header" }, this.menuButton(), this.backLink()),
      hero,
      el("div", { class: "kb-body" },
        el("div", { class: "kb-main" },
          base.description && el("p", { class: "kb-description", text: base.description }),
          el("div", { class: "kb-files-head" },
            el("h2", { class: "kb-block-title", text: "Files" }),
            el("span", { class: "kb-count", text: filesLabel(base.files.length) })),
          uploadBox, listBox),
        side));
  }

  hero(base, uploadBox, { count, total, pending }) {
    if (this.editing) return this.editForm(base);
    const more = iconButton("dots", "More options", "icon-btn kb-more", () => this.menu.open(more, [
      { label: "Edit details", icon: "pencil", onSelect: () => { this.editing = true; this.draw(); } },
      { separator: true },
      { label: "Delete base", icon: "trash", danger: true, onSelect: () => this.removeBase(base) },
    ]));
    more.setAttribute("aria-haspopup", "menu");
    const state = pending ? `${pending} processing` : "Ready";
    return [
      baseBadge(base, true),
      el("div", { class: "kb-hero-text" },
        el("h1", { text: base.name }),
        el("p", { class: "kb-summary", text: `${filesLabel(count)} · ${bytes(total)} · ${state}` })),
      el("button", { type: "button", class: "btn btn-primary kb-add", onclick: () => uploadBox.pick() }, icon("plus", "icon-sm"), el("span", { text: "Add files" })),
      more,
    ];
  }

  editForm(base) {
    const name = el("input", { id: "kbEditName", type: "text", class: "set-input kb-input", maxlength: NAME_MAX, autocomplete: "off" });
    const description = el("textarea", { id: "kbEditDescription", class: "set-textarea kb-textarea", maxlength: DESCRIPTION_MAX, rows: 3 });
    name.value = base.name;
    description.value = base.description;
    const error = el("p", { class: "kb-field-error", hidden: true });
    const save = (event) => {
      event.preventDefault();
      const value = name.value.trim();
      const taken = this.store.bases.some((other) => other !== base && other.name.toLowerCase() === value.toLowerCase());
      if (!value || taken) {
        error.textContent = taken ? "A knowledge base with this name already exists." : "Give the base a name.";
        error.hidden = false;
        return;
      }
      this.store.update(base.id, { name: value, description: description.value });
      this.editing = false;
      this.onNotice("Details saved.");
      this.draw();
    };
    queueMicrotask(() => name.focus());
    return [el("form", { class: "kb-form kb-edit", onsubmit: save },
      this.field("Name", "kbEditName", name, error),
      this.field("Description", "kbEditDescription", description),
      el("div", { class: "kb-actions" },
        el("button", { type: "button", class: "btn", text: "Cancel", onclick: () => { this.editing = false; this.draw(); } }),
        el("button", { type: "submit", class: "btn btn-primary", text: "Save" })))];
  }

  sideFacts(base, { count, total, pending }) {
    const meta = (label, value) => el("div", { class: "kb-meta" }, el("span", { class: "kb-meta-label", text: label }), el("span", { text: value }));
    return [
      meta("Status", pending ? `${pending} of ${count} processing` : count ? "All files processed" : "No files"),
      meta("Files", String(count)),
      meta("Total size", bytes(total)),
      meta("Created", dateOf(base.createdAt)),
      meta("Last updated", dateOf(base.updatedAt)),
    ];
  }

  removeFile(base, entry) {
    this.store.removeFile(base.id, entry.id);
    this.onNotice(`“${entry.name}” removed.`);
    this.draw();
  }

  async removeBase(base) {
    const sure = await this.confirm({
      title: "Delete this knowledge base?",
      text: `“${base.name}” and its ${filesLabel(base.files.length)} will be deleted. This can't be undone.`,
      okLabel: "Delete", danger: true,
    });
    if (!sure) return;
    this.store.remove(base.id);
    this.onNotice(`“${base.name}” deleted.`);
    this.onOpen("");
  }
}
