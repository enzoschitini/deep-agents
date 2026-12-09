import { bytes } from "../js/core/format.js";
import { el, icon, iconButton } from "../js/ui/dom.js";
import { ACCEPT_ATTR, ACCEPTED, problemWith, toEntry } from "./store.js";

const PALETTE = ["#d97757", "#7c8f6a", "#6a9bcc", "#a3689b", "#c9a14a"];
const hashOf = (text) => [...text].reduce((sum, char) => (sum * 31 + char.charCodeAt(0)) % 997, 7);

export const dateOf = (time) => new Date(time).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });

export function filesLabel(count) {
  return count === 1 ? "1 file" : `${count} files`;
}

/** Cor estável de uma base, escolhida pelo id. */
export const baseColor = (base) => PALETTE[hashOf(base.id) % PALETTE.length];

/** Ícone de uma base: quadrado colorido (cor estável pelo id) com o desenho de banco de dados. */
export function baseBadge(base, large = false) {
  const badge = el("span", { class: large ? "kb-badge kb-badge-lg" : "kb-badge" }, icon("database"));
  badge.style.setProperty("--kb-color", baseColor(base));
  return badge;
}

/** Estado de um arquivo: "Processing" (com anel girando) ou "Processed". */
export function statusPill(status) {
  const done = status === "processed";
  return el("span", { class: done ? "kb-status is-done" : "kb-status is-busy" },
    done ? icon("check", "icon-sm") : el("span", { class: "kb-spinner", "aria-hidden": "true" }),
    el("span", { text: done ? "Processed" : "Processing" }));
}

/** Lista de arquivos de uma base (ou do rascunho). `onRemove(entry)` é chamado pelo botão de remover. */
export function fileList(entries, { onRemove }) {
  if (!entries.length) return el("p", { class: "kb-empty-files", text: "No files yet" });
  const rows = entries.map((entry) => el("div", { class: "kb-file", role: "row" },
    el("span", { class: "kb-file-icon" }, icon("file")),
    el("span", { class: "kb-file-name", title: entry.name, text: entry.name }),
    el("span", { class: "kb-file-type", text: ACCEPTED[entry.ext] ?? entry.ext.toUpperCase() }),
    el("span", { class: "kb-file-size", text: bytes(entry.size) }),
    statusPill(entry.status),
    iconButton("trash", `Remove ${entry.name}`, "icon-btn kb-file-remove", () => onRemove(entry))));
  return el("div", { class: "kb-file-list", role: "table", "aria-label": "Files" }, ...rows);
}

/**
 * Área de envio: arrastar ou escolher. Valida tipo e tamanho; os aceitos viram entradas "processando"
 * e chegam em `onAdd(entradas)`, os recusados aparecem sob a área. `existing()` devolve os arquivos já na base.
 */
export function uploader({ existing, onAdd }) {
  const errors = el("ul", { class: "kb-errors", hidden: true });
  const input = el("input", { type: "file", multiple: true, accept: ACCEPT_ATTR, hidden: true });
  const zone = el("div", { class: "kb-drop" },
    el("span", { class: "kb-drop-badge" }, icon("download", "kb-drop-icon")),
    el("div", { class: "kb-drop-text" },
      el("span", { class: "kb-drop-title" }, "Drag files here or ",
        el("button", { type: "button", class: "kb-link", text: "browse", onclick: () => input.click() })),
      el("span", { class: "kb-drop-hint", text: "TXT, PDF, DOCX or CSV · each smaller than 50 MB" })));

  const take = (files) => {
    const accepted = [];
    const problems = [];
    for (const file of files) {
      const problem = problemWith(file, [...existing(), ...accepted]);
      if (problem) problems.push(problem);
      else accepted.push(toEntry(file));
    }
    errors.replaceChildren(...problems.map((text) => el("li", { text })));
    errors.hidden = !problems.length;
    if (accepted.length) onAdd(accepted);
  };

  input.addEventListener("change", () => {
    take([...input.files]);
    input.value = "";
  });
  zone.addEventListener("dragover", (event) => {
    event.preventDefault();
    zone.classList.add("is-over");
  });
  zone.addEventListener("dragleave", () => zone.classList.remove("is-over"));
  zone.addEventListener("drop", (event) => {
    event.preventDefault();
    zone.classList.remove("is-over");
    take([...event.dataTransfer.files]);
  });

  const node = el("div", { class: "kb-uploader" }, zone, errors, input);
  node.pick = () => input.click();
  return node;
}
