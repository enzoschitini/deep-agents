import { el, icon } from "../../ui/dom.js";
import { extension } from "./card.js";

const STACKED = 3;

const title = (name) => String(name || "").replace(/\.[a-z0-9]{1,5}$/i, "");

function sheet(file) {
  const kind = String(file.file_name || "").includes(".") ? extension({ name: file.file_name }) : "";
  return el("span", { class: "sheet", "data-kind": kind, "aria-hidden": "true" },
    el("span", { class: "sheet-kind", text: kind }));
}

/** I file consultati per una risposta, dal più pertinente: chiusi in una pila, aperti su uno scaffale. */
export function sourceShelf(documents) {
  const count = documents.length === 1 ? "1 source" : `${documents.length} sources`;
  return el("details", { class: "documents" },
    el("summary", {},
      el("span", { class: "sheet-stack" }, ...documents.slice(0, STACKED).map(sheet)),
      el("span", { text: count }),
      icon("chevron", "documents-chevron")),
    el("ul", { class: "shelf" }, ...documents.map((file) => el("li", { class: "document", title: file.file_name },
      sheet(file),
      el("span", { class: "document-name", text: title(file.file_name) })))));
}
