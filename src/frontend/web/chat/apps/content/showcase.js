import { el } from "../../js/ui/dom.js";
import { LANGUAGES, MODELS, PLATFORMS, STARTERS, TONES } from "./state.js";

/**
 * Vitrine do Content Studio na página da aplicação: `slides` (carrossel) e `sections` (blocos depois de "Details").
 * Tudo é desenhado em SVG com as cores do tema (claro/escuro).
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
const canvas = (...children) => s("svg", { viewBox: `0 0 ${W} ${H}`, class: "kc-art", role: "img", "aria-hidden": "true" }, s("rect", { width: W, height: H, class: "kc-bg" }), ...children);
const card = (x, y, width, height, radius = 14, cls = "kc-card") => s("rect", { x, y, width, height, rx: radius, class: cls });
const lines = (x, y, widths, gap = 13) => widths.map((width, i) => s("rect", { x, y: y + i * gap, width, height: 6, rx: 3, class: "kc-line" }));
const dot = (cx, cy, color, r = 5) => s("circle", { cx, cy, r, fill: color });
const pill = (x, y, width, text, on = false) => s("g", {}, s("rect", { x, y, width, height: 22, rx: 11, class: on ? "kc-pill kc-pill-on" : "kc-pill" }), t(x + width / 2, y + 15, text, "kc-mid kc-s"));
const color = (id) => PLATFORMS.find((platform) => platform.id === id).color;

function flowArt() {
  const drafts = [["instagram", "Instagram", 28], ["linkedin", "LinkedIn", 138], ["x", "X thread", 248]];
  return canvas(
    card(20, 20, 250, 320, 18),
    t(38, 50, "Your idea", "kc-h"),
    ...lines(38, 66, [196, 210, 150], 14),
    t(38, 134, "Channels", "kc-m"),
    pill(38, 142, 78, "Instagram", true), pill(122, 142, 76, "LinkedIn", true), pill(204, 142, 36, "X", true),
    pill(38, 170, 56, "Blog"), pill(100, 170, 56, "Email"), pill(162, 170, 78, "Reels"),
    t(38, 220, "Sources (optional)", "kc-m"),
    card(38, 228, 214, 34, 10), s("rect", { x: 48, y: 239, width: 12, height: 12, rx: 3, class: "kc-check" }), t(68, 250, "Q3 report · 4 files", "kc-s"),
    s("rect", { x: 38, y: 288, width: 214, height: 34, rx: 17, class: "kc-go" }), t(145, 310, "Write", "kc-mid kc-white"),
    ...drafts.flatMap(([id, name, y]) => [
      s("path", { d: `M272 180 C300 180 300 ${y + 44} 320 ${y + 44}`, class: "kc-link", fill: "none" }),
      card(322, y, 338, 96, 14),
      dot(340, y + 18, color(id)), t(352, y + 22, name, "kc-h"),
      ...lines(340, y + 38, [290, 270, 180], 14),
    ]));
}

function sourcesArt() {
  return canvas(
    card(20, 20, 270, 320, 18),
    t(38, 50, "Knowledge", "kc-h"),
    ...["Brand guidelines", "Q3 report", "Customer interviews"].flatMap((name, i) => [
      card(38, 66 + i * 58, 234, 48, 12, i === 1 ? "kc-pick" : "kc-card"),
      s("rect", { x: 50, y: 84 + i * 58, width: 14, height: 14, rx: 4, class: i === 1 ? "kc-check kc-on" : "kc-check" }),
      t(74, 80 + i * 58, name, "kc-t"), t(74, 98 + i * 58, i === 2 ? "3 of 5 files ready" : "4 files ready", "kc-m"),
    ]),
    t(38, 258, "Pasted text", "kc-m"), card(38, 266, 234, 30, 10), ...lines(48, 277, [150], 10),
    t(38, 326, "Grounding: blend with the brief", "kc-m"),
    card(310, 20, 350, 320, 18),
    dot(330, 46, color("linkedin")), t(342, 50, "LinkedIn post", "kc-h"),
    ...lines(330, 70, [310, 290, 300, 180], 15),
    s("rect", { x: 330, y: 140, width: 310, height: 52, rx: 10, class: "kc-quote" }),
    t(342, 160, "From “Q3 report”: the numbers show steady", "kc-s"), t(342, 176, "progress when the basics are done well.", "kc-s"),
    ...lines(330, 212, [250, 160], 15),
    s("rect", { x: 330, y: 262, width: 310, height: 58, rx: 10, class: "kc-card" }),
    t(344, 282, "Sources used (2)", "kc-t"), t(344, 300, "Q3 report · Brand guidelines", "kc-m"), t(344, 314, "Excerpts are simulated in this preview", "kc-m"));
}

function refineArt() {
  return canvas(
    card(80, 20, 520, 320, 18),
    dot(104, 48, color("instagram")), t(118, 52, "Instagram caption", "kc-h"),
    s("rect", { x: 380, y: 36, width: 78, height: 24, rx: 9, class: "kc-seg" }),
    s("rect", { x: 384, y: 39, width: 22, height: 18, rx: 6, class: "kc-seg-on" }), t(395, 52, "A", "kc-mid kc-s"), t(421, 52, "B", "kc-mid kc-m"), t(447, 52, "C", "kc-mid kc-m"),
    t(480, 52, "‹ v3/3 ›", "kc-m"), t(560, 52, "412 / 2200", "kc-m"),
    s("rect", { x: 100, y: 72, width: 480, height: 128, rx: 12, class: "kc-quote" }),
    t(116, 96, "Stop scrolling. Our new coffee subscription changes the game. 🔥", "kc-s"),
    ...lines(116, 112, [420, 380, 400], 16),
    t(116, 176, "#coffee #subscription #gamechanger", "kc-tag"),
    ...["Shorter", "Longer", "Friendlier", "No emoji", "Add CTA", "New take"].map((label, i) => pill(100 + [0, 66, 128, 208, 288, 360][i], 214, [60, 56, 74, 72, 64, 70][i], label, i === 3)),
    s("rect", { x: 100, y: 254, width: 330, height: 32, rx: 16, class: "kc-ask" }), t(116, 274, "Ask for a change: “shorter, no emoji”…", "kc-m"),
    t(100, 316, "v1 First draft  →  v2 Shorter  →  v3 No emoji", "kc-m"),
    pill(500, 292, 80, "→ Reels"));
}

function voiceArt() {
  const sliders = [["Creativity", 0.6], ["Variations", 0.66]];
  return canvas(
    card(20, 20, 300, 320, 18),
    t(38, 50, "Tone", "kc-h"),
    ...TONES.slice(0, 6).flatMap((tone, i) => {
      const x = 38 + (i % 2) * 132;
      const y = 62 + Math.floor(i / 2) * 46;
      return [card(x, y, 124, 38, 10, i === 3 ? "kc-pick" : "kc-card"), t(x + 10, y + 16, tone.name, "kc-t"), t(x + 10, y + 30, tone.hint, "kc-m")];
    }),
    t(38, 224, "Language", "kc-h"),
    ...LANGUAGES.map(([, name], i) => pill(38 + i * 92, 234, 84, name, i === 1)),
    t(38, 292, "Length", "kc-h"),
    ...["Short", "Medium", "Long"].map((label, i) => pill(38 + i * 92, 302, 84, label, i === 1)),
    card(340, 20, 320, 320, 18),
    ...sliders.flatMap(([label, value], i) => {
      const y = 56 + i * 56;
      return [t(360, y, label, "kc-t"), s("rect", { x: 360, y: y + 14, width: 280, height: 4, rx: 2, class: "kc-track" }), s("rect", { x: 360, y: y + 14, width: 280 * value, height: 4, rx: 2, class: "kc-fill" }), s("circle", { cx: 360 + 280 * value, cy: y + 16, r: 7, class: "kc-knob" })];
    }),
    ...MODELS.map((model, i) => [card(360, 178 + i * 52, 280, 44, 12, i === 0 ? "kc-pick" : "kc-card"), t(374, 196 + i * 52, model.name, "kc-t"), t(374, 212 + i * 52, model.hint.split(".")[0], "kc-m")]).flat(),
    t(360, 166, "Model", "kc-h"));
}

export const slides = [
  { title: "One idea, every channel", art: flowArt,
    text: "Write the idea once, tick the channels and get a draft for each: an Instagram caption, a LinkedIn post, an X thread, a Reels script, a blog intro, a newsletter or ad copy, each in the shape the channel expects." },
  { title: "Ground it in your own documents", art: sourcesArt,
    text: "Optional, and one click away: pick a knowledge base, paste a text or add a link. The writer draws its facts from them, shows the excerpts it used and can end the post with a “Source:” line." },
  { title: "Refine without starting over", art: refineArt,
    text: "Every channel comes with variations (A, B, C). Shorten, lengthen, change the voice, switch language, or just ask for a change in your own words. Each tweak becomes a new version you can step back to." },
  { title: "Set the voice once", art: voiceArt,
    text: "Tone, language, length, audience, emoji, hashtags and the closing call to action live in a side panel, next to the model, the creativity and the words you never want to see." },
];

const STEPS = [
  ["Write the idea", "A launch, a tip, an event, a story. A sentence is enough, or pick a starting point."],
  ["Pick the channels", "Choose one or many. Each gets its own format, length and hashtags."],
  ["Add sources (optional)", "Attach a knowledge base, a pasted text or a link so the writing stays grounded."],
  ["Refine and take it", "Switch variations, tweak with a click or a sentence, copy a draft or export them all."],
];

const CONTROLS = [
  ["Channels", `${PLATFORMS.length} formats, from a 280-character post to a newsletter.`],
  ["Tone", `${TONES.map((tone) => tone.name).join(", ")}.`],
  ["Language", `${LANGUAGES.map(([, name]) => name).join(", ")}, and a one-click translation on every draft.`],
  ["Length and audience", "How many supporting points to write, and who they are aimed at."],
  ["Emoji, hashtags and CTA", "Switch each on or off, and write your own call to action."],
  ["Sources", "Knowledge bases, pasted text and links, blended with the brief or followed closely."],
  ["Model and creativity", `${MODELS.map((model) => model.name).join(", ")}: speed, cost and how bold the openings are.`],
  ["Words to avoid", "Lines that use them are left out of the draft."],
];

const USES = [
  ["Launches and announcements", "The same news, adapted for each channel in one go."],
  ["Content from documents", "Turn a report or a transcript into a week of posts."],
  ["Campaigns", "Email, social and ad copy that sound like one voice."],
  ["Repurposing", "Take a draft that worked and turn it into another channel."],
];

const FACTS = [
  ["Preview", `This first version is a simulation: the drafts are written in your browser from templates. No model is called and nothing costs money; times and costs are estimates. ${STARTERS.length} starting points are included to try it out.`],
  ["Sources in the preview", "Knowledge bases are matched by file name and the excerpts are simulated: your files are never read. Pasted text is the exception, its sentences are used for real."],
  ["Same seed, same draft", "A draft is rebuilt from its seed and settings, so every version you step back to is exactly what you saw."],
  ["Some settings are saved only", "The model, the brand voice and the system prompt are kept for the real writer. In the preview they affect the estimate, not the words."],
  ["Your chat", "The conversation and the settings are saved in this browser, so you can pick up where you left off."],
  ["Shortcuts", "Enter writes, Shift+Enter adds a line, Esc stops, and Enter in a draft’s “Ask for a change” box applies it."],
];

const grid = (className, items) => el("div", { class: className }, ...items);

export const sections = [
  { title: "How it works", build: () => el("ol", { class: "kc-steps" }, ...STEPS.map(([title, text], index) => el("li", { class: "kc-step" },
    el("span", { class: "kc-step-num", text: String(index + 1) }),
    el("span", {}, el("strong", { text: title }), el("span", { text }))))) },
  { title: "Everything you can control", build: () => grid("kc-controls", CONTROLS.map(([title, text]) => el("div", { class: "kc-control" },
    el("strong", { text: title }), el("span", { text })))) },
  { title: "Where it fits", build: () => grid("kc-uses", USES.map(([title, text]) => el("div", { class: "kc-use" },
    el("strong", { text: title }), el("span", { text })))) },
  { title: "Good to know", build: () => el("dl", { class: "app-card-box" }, ...FACTS.map(([label, text]) =>
    el("div", { class: "app-fact" }, el("dt", { text: label }), el("dd", { text })))) },
];
