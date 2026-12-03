import { el } from "../../js/ui/dom.js";
import { TYPES } from "./schema.js";
import { TEMPLATES } from "./templates.js";

/**
 * Vitrine do Parser na página da aplicação: `slides` (carrossel) e `sections` (blocos depois de "Details").
 * As imagens são ilustrações desenhadas em SVG (seguem o tema claro/escuro), não capturas de tela.
 */

const SVG = "http://www.w3.org/2000/svg";
const W = 680;
const H = 360;

const s = (tag, attrs = {}, ...children) => {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  node.append(...children.filter((child) => child !== null && child !== undefined));
  return node;
};
const t = (x, y, text, cls) => s("text", { x, y, class: cls }, text);
const canvas = (...children) => s("svg", { viewBox: `0 0 ${W} ${H}`, class: "ps-art", role: "img", "aria-hidden": "true" },
  s("rect", { width: W, height: H, class: "ps-bg" }), ...children);
const card = (x, y, width, height) => s("rect", { x, y, width, height, rx: 12, class: "ps-card" });
const pill = (x, y, width, text, cls) => s("g", {}, s("rect", { x, y, width, height: 24, rx: 12, class: `ps-pill ${cls}` }), t(x + width / 2, y + 16, text, `ps-mid ps-pill-text ${cls}`));
const link = (d) => s("path", { d, class: "ps-line" });
const wrap = (text, max) => text.split(" ").reduce((lines, word) => {
  const last = lines.at(-1);
  if (last !== undefined && `${last} ${word}`.length <= max) lines[lines.length - 1] = `${last} ${word}`;
  else lines.push(word);
  return lines;
}, []);

function field(x, y, width, type, name) {
  const info = TYPES[type];
  return s("g", {},
    s("rect", { x, y, width, height: 40, rx: 10, class: "ps-card" }),
    s("rect", { x: x + 8, y: y + 8, width: 24, height: 24, rx: 7, fill: info.color }),
    t(x + 20, y + 24.5, info.glyph, "ps-glyph"),
    t(x + 42, y + 25, name, "ps-t"),
    t(x + width - 10, y + 25, info.label, "ps-m ps-end"));
}

function schemaArt() {
  const rows = [["string", "vendor"], ["string", "due_date?"], ["enum", "status"], ["number", "total"], ["array", "items"]];
  return canvas(
    ...rows.map((_, index) => link(`M190 160 C215 160 215 ${48 + index * 56} 240 ${48 + index * 56}`)),
    link("M430 272 H470"),
    field(20, 140, 170, "object", "invoice"),
    ...rows.map(([type, name], index) => field(240, 28 + index * 56, 190, type, name)),
    field(470, 252, 180, "object", "line_item"),
    t(20, 336, "Each field has a type, a description and a required switch.", "ps-m"));
}

function textToJsonArt() {
  const source = ["INVOICE INV-2026-0417", "Harbor & Pine Supplies Ltd.", "Due date: 2026-12-03", "Kraft mailer boxes  200 x 1.85", "Express shipping (DHL)  32.00", "Total due: 766.68 GBP", "Status: UNPAID"];
  const json = [["{", 0], ['"vendor": "Harbor & Pine",', 1], ['"due_date": "2026-12-03",', 1], ['"status": "unpaid",', 1], ['"total": 766.68,', 1], ['"items": [ … 4 ]', 1], ["}", 0]];
  return canvas(
    card(20, 24, 290, 312), card(370, 24, 290, 312),
    t(38, 54, "Text", "ps-h"), t(388, 54, "JSON", "ps-h"),
    s("rect", { x: 30, y: 120, width: 270, height: 22, rx: 6, class: "ps-mark" }),
    s("rect", { x: 30, y: 198, width: 270, height: 22, rx: 6, class: "ps-mark" }),
    ...source.map((line, index) => t(40, 84 + index * 26, line, "ps-mono")),
    ...json.map(([line, depth], index) => t(388 + depth * 14, 84 + index * 26, line, "ps-mono")),
    link("M310 180 H322"), link("M358 180 H370"),
    s("circle", { cx: 340, cy: 180, r: 18, class: "ps-chip" }),
    t(340, 185, "{ }", "ps-mid ps-chip-text"),
    t(340, 216, "schema", "ps-mid ps-m"),
    pill(386, 296, 258, "✓ Valid against the schema", "ps-ok-pill"));
}

function retryArt() {
  const attempt = (y, name, state, stateCls, rating, ratingBad, note, noteCls) => [
    card(20, y, 640, 130),
    t(40, y + 34, name, "ps-h"), pill(560, y + 16, 80, state, stateCls),
    s("rect", { x: 34, y: y + 52, width: 270, height: 22, rx: 6, class: ratingBad ? "ps-mark-err" : "ps-mark-ok" }),
    t(40, y + 68, `"rating": ${rating},`, "ps-mono"),
    t(40, y + 96, '"comment": "Amazing product"', "ps-mono"),
    t(330, y + 68, note, `ps-mono ${noteCls}`),
  ];
  return canvas(
    ...attempt(24, "Attempt 1", "Rejected", "ps-err-pill", 10, true, "Input should be ≤ 5", "ps-err"),
    ...attempt(206, "Attempt 2", "Accepted", "ps-ok-pill", 5, false, "✓ Valid against the schema", "ps-ok"),
    link("M340 154 V206"), s("path", { d: "M334 198 L340 206 L346 198", class: "ps-line" }),
    t(356, 186, "the error goes back to the model", "ps-m"));
}

function templatesArt() {
  const shown = TEMPLATES.slice(0, 3);
  return canvas(...shown.flatMap((template, index) => {
    const x = 20 + index * 220;
    const types = template.schema ? [...new Set(template.schema.map((node) => node.type))] : ["object", "string", "integer"];
    return [
      card(x, 40, 200, 280),
      ...types.slice(0, 5).map((type, position) => s("g", {},
        s("rect", { x: x + 16 + position * 34, y: 60, width: 28, height: 28, rx: 8, fill: TYPES[type].color }),
        t(x + 30 + position * 34, 79, TYPES[type].glyph, "ps-glyph"))),
      t(x + 16, 126, template.name, "ps-h"),
      ...wrap(template.hint, 26).map((line, row) => t(x + 16, 152 + row * 20, line, "ps-m")),
      pill(x + 16, 284, 96, "Load template", "ps-chip-pill"),
    ];
  }));
}

export const slides = [
  { title: "Design the shape of your data", art: schemaArt,
    text: "Build the schema on a visual board: text, numbers, choices, lists and nested objects. Describe each field so the model knows what to look for, and mark it required or optional." },
  { title: "Paste any text, get clean JSON", art: textToJsonArt,
    text: "Emails, invoices, reviews, transcripts. A system prompt tells the model how to read the text; the schema decides exactly what comes out." },
  { title: "Validated, and corrected when it isn’t", art: retryArt,
    text: "Every result is checked against your schema. If a value is wrong, the model is shown the error and tries again, up to the number of retries you choose." },
  { title: "Start from a ready-made template", art: templatesArt,
    text: "Load a complete scenario (a simple example, customer comments or invoice extraction) with text, prompt and schema, then change whatever you like." },
];

const STEPS = [
  ["Define the schema", "Add fields on the board and set their type, description and whether they are required."],
  ["Give it a text", "Write or paste the text, or upload a text file, and adjust the system prompt if you want."],
  ["Run", "The model reads the text and answers in the shape you described."],
  ["Get valid JSON", "The result is checked against the schema, retried if needed, and shown with its tokens, time and cost."],
];

const USES = [
  ["Invoices and receipts", "Vendor, dates, line items and totals, copied as printed."],
  ["Customer feedback", "Sentiment, topics and follow-ups for a whole batch of reviews."],
  ["Emails and tickets", "Who asked what, how urgent it is and what to do next."],
  ["Forms and documents", "Turn free-form paperwork into fields your systems accept."],
];

const FACTS = [
  ["Validation", "Output that does not match the schema is never accepted."],
  ["Retries", "Choose none or up to 3: each retry shows the model what was wrong."],
  ["Model", "Runs with the model you pick. Each result shows tokens, time and cost."],
  ["Input", "Paste a text or upload a TXT, MD, CSV, JSON, LOG, HTML or XML file, up to 1 MB."],
  ["Your draft", "Schema and settings are saved in this browser, so you can pick up where you left off."],
  ["Schema", "See the JSON Schema generated from your board, and copy the result as JSON."],
];

const grid = (className, items) => el("div", { class: className }, ...items);

export const sections = [
  { title: "How it works", build: () => el("ol", { class: "ps-steps" }, ...STEPS.map(([title, text], index) => el("li", { class: "ps-step" },
    el("span", { class: "ps-step-num", text: String(index + 1) }),
    el("span", {}, el("strong", { text: title }), el("span", { text }))))) },
  { title: "Everything you can define", build: () => grid("ps-types", Object.values(TYPES).map((info) => {
    const glyph = el("span", { class: "ps-type-glyph", text: info.glyph });
    glyph.style.setProperty("--c", info.color);
    return el("div", { class: "ps-type" }, glyph, el("span", { class: "ps-type-text" },
      el("strong", { text: info.label }), el("span", { text: info.hint })));
  })) },
  { title: "Where it fits", build: () => grid("ps-uses", USES.map(([title, text]) => el("div", { class: "ps-use" },
    el("strong", { text: title }), el("span", { text })))) },
  { title: "Good to know", build: () => el("dl", { class: "app-card-box" }, ...FACTS.map(([label, text]) =>
    el("div", { class: "app-fact" }, el("dt", { text: label }), el("dd", { text })))) },
];
