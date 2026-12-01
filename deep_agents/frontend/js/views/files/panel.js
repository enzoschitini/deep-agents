import { parseCsv } from "../../core/csv.js";
import { logger } from "../../core/log.js";
import { copyButton } from "../../ui/clipboard.js";
import { segmented } from "../../ui/controls.js";
import { byId, el, icon, iconButton } from "../../ui/dom.js";
import { downloadUrl, extension } from "./card.js";

const log = logger("file-panel");
const MAX_ROWS = 500;
const TEXTUAL = new Set(["html", "text", "csv"]);
const WITH_SOURCE = new Set(["html", "csv"]);
const VIEWS = [["preview", "Anteprima"], ["source", "Codice"]];

/** Pannello laterale che mostra un allegato. `api` legge il contenuto; `sanitize` ripulisce l'HTML del Word. */
export class FilePanel {
  constructor({ api, sanitize }) {
    this.api = api;
    this.sanitize = sanitize;
    this.node = byId("filePanel");
    this.app = byId("app");
    this.file = null;
    this.view = "preview";
    this.request = 0;
    this.text = null;
  }

  get isOpen() {
    return this.file !== null;
  }

  open(file) {
    try {
      this.file = file;
      this.view = "preview";
      this.text = null;
      this.body = el("div", { class: "file-body" });
      this.node.replaceChildren(this.header(file), this.body);
      this.node.hidden = false;
      this.app.classList.add("file-open-panel");
      this.draw();
    } catch (error) {
      log.error("allegato non aperto", file, error);
    }
  }

  close() {
    if (!this.isOpen) return;
    this.file = this.text = null;
    this.request += 1;
    this.node.hidden = true;
    this.node.replaceChildren();
    this.app.classList.remove("file-open-panel");
  }

  header(file) {
    const tools = el("div", { class: "file-tools" });
    if (WITH_SOURCE.has(file.kind)) {
      tools.append(segmented("Vista del file", VIEWS, this.view, (view) => {
        this.view = view;
        this.draw();
      }));
    }
    if (TEXTUAL.has(file.kind)) tools.append(copyButton("Copia contenuto", () => this.text ?? "", "icon-btn"));
    tools.append(
      el("a", { class: "icon-btn", href: downloadUrl(file), download: file.name, "aria-label": "Scarica", title: "Scarica" }, icon("download")),
      iconButton("x", "Chiudi il file", "icon-btn file-close", () => this.close()));
    return el("header", { class: "file-header" },
      el("div", { class: "file-title" },
        el("h2", { text: file.name, title: file.path || file.name }), el("span", { text: extension(file) })),
      tools);
  }

  async draw() {
    const current = ++this.request;
    const file = this.file;
    this.message("Caricamento…");
    try {
      const content = await this.content(file);
      if (current !== this.request) return;
      this.body.replaceChildren(...content);
    } catch (error) {
      if (current !== this.request) return;
      log.error("contenuto non disponibile", file, error);
      this.message(`Non riesco a mostrare il file: ${error.message}`, file);
    }
  }

  message(text, file) {
    this.body.replaceChildren(el("div", { class: "file-message" }, el("p", { text }),
      file && el("a", { class: "btn", href: downloadUrl(file), download: file.name, text: "Scarica il file" })));
  }

  async content(file) {
    if (TEXTUAL.has(file.kind)) this.text = this.text ?? await this.api.fileText(file.id);
    if (this.view === "source") return [this.source()];
    if (file.kind === "html") return [this.frame(file, "allow-scripts")];
    if (file.kind === "text") return [this.source()];
    if (file.kind === "csv") return this.table();
    if (file.kind === "pdf") return this.pdf(file);
    return this.word(file);
  }

  source() {
    return el("pre", { class: "file-source", text: this.text });
  }

  frame(file, sandbox) {
    return el("iframe", {
      class: `file-frame ${file.kind}`, src: `/api/files/${encodeURIComponent(file.id)}`, title: file.name,
      sandbox, referrerpolicy: "no-referrer",
    });
  }

  table() {
    const { rows, truncated } = parseCsv(this.text, MAX_ROWS + 1);
    if (!rows.length) return [el("div", { class: "file-message" }, el("p", { text: "Il file è vuoto." }))];
    const [head, ...body] = rows;
    const table = el("div", { class: "file-table" }, el("table", {},
      el("thead", {}, el("tr", {}, ...head.map((text) => el("th", { text, scope: "col" })))),
      el("tbody", {}, ...body.map((cells) => el("tr", {}, ...cells.map((text) => el("td", { text })))))));
    return truncated ? [table, el("p", { class: "file-note", text: `Mostrate le prime ${MAX_ROWS} righe. Scarica il file per vederle tutte.` })] : [table];
  }

  async pdf(file) {
    await this.api.fileExists(file.id);
    return [
      this.frame(file),
      el("p", { class: "file-note" }, el("a", {
        href: `/api/files/${encodeURIComponent(file.id)}`, target: "_blank", rel: "noopener", text: "Apri il PDF in una nuova scheda",
      })),
    ];
  }

  async word(file) {
    if (!/\.docx$/i.test(file.name)) throw new Error("l'anteprima funziona solo con i file .docx");
    const { html } = await this.api.filePreview(file.id);
    return [el("div", { class: "file-document answer" }, this.sanitize(html))];
  }
}
