import { bytes } from "../../core/format.js";
import { el, icon } from "../../ui/dom.js";

export const extension = (file) => String(file.name || "").split(".").pop().toUpperCase();

export const downloadUrl = (file) => `/api/files/${encodeURIComponent(file.id)}?download=1`;

export function fileCard(file, onOpen) {
  const open = el("button", {
    type: "button", class: "file-open", "aria-label": `Open ${file.name}`, onclick: () => onOpen?.(file),
  },
  el("span", { class: "file-badge" }, icon("file")),
  el("span", { class: "file-info" },
    el("span", { class: "file-name", text: file.name }),
    el("span", { class: "file-meta", text: `${extension(file)} · ${bytes(file.size)}` })));
  const download = el("a", {
    class: "icon-btn file-download", href: downloadUrl(file), download: file.name,
    "aria-label": `Download ${file.name}`, title: "Download",
  }, icon("download"));
  return el("div", { class: "file-card", "data-id": file.id }, open, download);
}
