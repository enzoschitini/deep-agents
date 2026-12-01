import { Marked } from "../../vendor/marked.js";
import DOMPurify from "../../vendor/purify.js";
import { logger } from "../core/log.js";
import { copyButton } from "./clipboard.js";
import { el } from "./dom.js";

const log = logger("markdown");

const SAFE_LINK = /^(https?:|mailto:)/i;
const FORBIDDEN_TAGS = ["img", "picture", "source", "style", "form", "input", "button", "select", "textarea", "iframe",
  "video", "audio", "svg", "math", "dialog"];

const escapeHtml = (text) => String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** Trasforma il Markdown del modello in nodi sicuri: niente script, stili, immagini remote o link non web. */
export class Markdown {
  constructor() {
    this.parser = new Marked({
      gfm: true,
      breaks: true,
      renderer: {
        checkbox: ({ checked }) => (checked ? "☑ " : "☐ "),
        image: ({ href, text }) => `<a href="${escapeHtml(href)}">${escapeHtml(text || href)}</a>`,
      },
    });
    this.purifier = DOMPurify(window);
    this.purifier.addHook("uponSanitizeAttribute", (node, data) => {
      if (data.attrName === "class" && node.nodeName !== "CODE") data.keepAttr = false;
      if (data.attrName === "href" && !SAFE_LINK.test(data.attrValue.trim())) data.keepAttr = false;
    });
    this.purifier.addHook("afterSanitizeAttributes", (node) => {
      if (node.nodeName !== "A" || !node.hasAttribute("href")) return;
      node.setAttribute("target", "_blank");
      node.setAttribute("rel", "noopener noreferrer");
    });
  }

  render(source) {
    try {
      const fragment = this.purifier.sanitize(this.parser.parse(String(source ?? "")), {
        RETURN_DOM_FRAGMENT: true, FORBID_TAGS: FORBIDDEN_TAGS, FORBID_ATTR: ["style", "id", "name"],
        ALLOW_DATA_ATTR: false,
      });
      this.decorate(fragment);
      return fragment;
    } catch (error) {
      log.error("Markdown non interpretato", error);
      const fallback = document.createDocumentFragment();
      fallback.append(el("p", { text: String(source ?? "") }));
      return fallback;
    }
  }

  sanitize(html) {
    try {
      return this.purifier.sanitize(String(html ?? ""), {
        RETURN_DOM_FRAGMENT: true, FORBID_TAGS: FORBIDDEN_TAGS, FORBID_ATTR: ["style", "id", "name"],
        ALLOW_DATA_ATTR: false,
      });
    } catch (error) {
      log.error("HTML non ripulito", error);
      return document.createDocumentFragment();
    }
  }

  decorate(fragment) {
    for (const table of fragment.querySelectorAll("table")) {
      const wrap = el("div", { class: "table-wrap" });
      table.replaceWith(wrap);
      wrap.append(table);
    }
    for (const pre of fragment.querySelectorAll("pre")) {
      const language = pre.querySelector("code")?.className.match(/language-([\w+#.-]+)/)?.[1] ?? "";
      const block = el("div", { class: "code-block" });
      pre.replaceWith(block);
      const head = el("div", { class: "code-head" }, el("span", { text: language }),
        copyButton("Copia codice", () => pre.textContent.replace(/\n$/, "")));
      block.append(head, pre);
    }
  }
}
