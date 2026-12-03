import { el } from "../../js/ui/dom.js";
import { artUrl } from "./art.js";
import { MODELS, QUALITIES, RATIOS, STYLES } from "./state.js";

/**
 * Vitrine do Image Studio na página da aplicação: `slides` (carrossel) e `sections` (blocos depois de "Details").
 * As imagens dos slides vêm do próprio gerador do Image Studio; o resto é desenhado em SVG (segue o tema claro/escuro).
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
const canvas = (...children) => s("svg", { viewBox: `0 0 ${W} ${H}`, class: "ks-art", role: "img", "aria-hidden": "true" }, s("rect", { width: W, height: H, class: "ks-bg" }), ...children);
const card = (x, y, width, height, radius = 14) => s("rect", { x, y, width, height, rx: radius, class: "ks-card" });
const pill = (x, y, width, text, cls) => s("g", {}, s("rect", { x, y, width, height: 24, rx: 12, class: `ks-pill ${cls}` }), t(x + width / 2, y + 16, text, `ks-mid ks-pill-text ${cls}`));

let clipCount = 0;
/** Imagem gerada, recortada com cantos arredondados, dentro do SVG. */
function picture(key, prompt, seed, x, y, width, height, { style = "none", radius = 12 } = {}) {
  const id = `ks-clip-${clipCount++}`;
  const url = artUrl(key, { prompt, seed, width: Math.round(width * 4), height: Math.round(height * 4), style, detail: 0.8 });
  return s("g", {},
    s("clipPath", { id }, s("rect", { x, y, width, height, rx: radius })),
    s("image", { href: url, x, y, width, height, preserveAspectRatio: "xMidYMid slice", "clip-path": `url(#${id})` }),
    s("rect", { x, y, width, height, rx: radius, class: "ks-frame" }));
}

const sparkle = (x, y, size) => s("path", { d: `M${x} ${y - size} Q${x} ${y} ${x + size} ${y} Q${x} ${y} ${x} ${y + size} Q${x} ${y} ${x - size} ${y} Q${x} ${y} ${x} ${y - size} Z`, class: "ks-spark" });

function chatArt() {
  return canvas(
    card(20, 20, 640, 320, 18),
    s("rect", { x: 250, y: 40, width: 390, height: 34, rx: 17, class: "ks-user" }),
    t(266, 62, "A lighthouse on a rocky coast at golden hour", "ks-t"),
    s("circle", { cx: 46, cy: 112, r: 14, class: "ks-avatar" }), sparkle(46, 112, 6),
    t(72, 108, "Here are 2 images: an open sea, with calm water and soft haze.", "ks-m"),
    picture("ks-chat-1", "a lighthouse on a rocky coast at golden hour, waves", 11, 72, 126, 250, 188),
    picture("ks-chat-2", "a lighthouse on a rocky coast at golden hour, waves", 42, 334, 126, 250, 188),
    sparkle(572, 144, 9), sparkle(300, 300, 7));
}

function controlsArt() {
  const sliders = [["Temperature", 0.55], ["Guidance", 0.4], ["Steps", 0.7]];
  const ratios = RATIOS.slice(0, 4);
  return canvas(
    picture("ks-ctrl", "an ocean at sunset with a sailing boat", 7, 20, 20, 372, 320, { radius: 18 }),
    card(412, 20, 248, 320, 18),
    t(430, 48, "Aspect ratio", "ks-h"),
    ...ratios.map((ratio, i) => {
      const x = 430 + i * 54;
      const wide = ratio.value >= 1;
      return s("g", {},
        s("rect", { x, y: 58, width: 46, height: 40, rx: 9, class: i === 3 ? "ks-pick" : "ks-card" }),
        s("rect", { x: x + 23 - (wide ? 12 : 12 * ratio.value), y: 78 - (wide ? 12 / ratio.value : 12), width: wide ? 24 : 24 * ratio.value, height: wide ? 24 / ratio.value : 24, rx: 3, class: i === 3 ? "ks-shape-on" : "ks-shape" }),
        t(x + 23, 114, ratio.id, "ks-mid ks-m"));
    }),
    ...sliders.flatMap(([label, value], i) => {
      const y = 148 + i * 44;
      return [t(430, y, label, "ks-t"), s("rect", { x: 430, y: y + 12, width: 212, height: 4, rx: 2, class: "ks-track" }),
        s("rect", { x: 430, y: y + 12, width: 212 * value, height: 4, rx: 2, class: "ks-fill" }), s("circle", { cx: 430 + 212 * value, cy: y + 14, r: 7, class: "ks-knob" })];
    }),
    ...STYLES.slice(1, 5).map((style, i) => s("g", {},
      s("rect", { x: 430 + (i % 2) * 112, y: 284 + Math.floor(i / 2) * 26 - 8, width: 104, height: 22, rx: 8, class: "ks-card" }),
      s("rect", { x: 436 + (i % 2) * 112, y: 288 + Math.floor(i / 2) * 26 - 8, width: 14, height: 14, rx: 4, fill: ["#7a8b99", "#ff8a2b", "#ff7eb6", "#a18cd1"][i] }),
      t(456 + (i % 2) * 112, 300 + Math.floor(i / 2) * 26 - 8, style.name, "ks-m"))));
}

function stylesArt() {
  const shown = ["photo", "anime", "watercolor", "neon"];
  const names = Object.fromEntries(STYLES.map((style) => [style.id, style.name]));
  return canvas(...shown.flatMap((id, i) => {
    const x = 20 + i * 160;
    return [
      picture(`ks-style-${id}`, "a quiet cabin in a snowy pine forest at night", 5, x, 24, 150, 260, { style: id }),
      pill(x + 25, 298, 100, names[id], "ks-chip-pill"),
    ];
  }));
}

function variationsArt() {
  const prompt = "a ringed planet rising over a violet nebula";
  return canvas(
    picture("ks-var-0", prompt, 21, 20, 20, 205, 205),
    picture("ks-var-1", prompt, 22, 237, 20, 205, 205),
    picture("ks-var-2", prompt, 23, 454, 20, 205, 205),
    s("rect", { x: 237, y: 189, width: 205, height: 36, rx: 0, class: "ks-bar" }),
    s("rect", { x: 316, y: 196, width: 120, height: 22, rx: 8, class: "ks-bar-pill" }),
    t(376, 211, "Variations", "ks-mid ks-bar-text"),
    card(20, 244, 640, 96, 16),
    t(40, 274, "Make it yours", "ks-h"),
    t(40, 296, "Open any image full size, download it as PNG, JPEG or WebP,", "ks-m"),
    t(40, 314, "or ask for variations that keep the idea and change the details.", "ks-m"),
    pill(520, 272, 120, "Download PNG", "ks-chip-pill"), pill(520, 304, 120, "Variations", "ks-chip-pill"));
}

export const slides = [
  { title: "Describe it, watch it appear", art: chatArt,
    text: "Chat with the studio: write what you imagine and it paints one to four images, with a little magic while it works. Ask again, or ask for variations of the one you like." },
  { title: "Tune every detail", art: controlsArt,
    text: "A side panel holds the controls: aspect ratio and resolution, model and quality, temperature, guidance, steps and seed, plus a system prompt and a negative prompt." },
  { title: "A style for every mood", art: stylesArt,
    text: "Pick a look (photographic, cinematic, anime, 3D, watercolor, neon or minimal) and the same idea comes back in a completely different light." },
  { title: "Variations, full size, download", art: variationsArt,
    text: "Open any image in full screen and flip through the whole chat. Download at the size you chose, in the format you prefer, or reuse its exact settings." },
];

const STEPS = [
  ["Write your idea", "Describe a scene, a subject, a mood. Short is fine: the model can enrich the prompt for you."],
  ["Set the frame", "Choose the aspect ratio, resolution, style and how many images you want."],
  ["Watch it appear", "The studio shows each step while it works, then reveals the images in the chat."],
  ["Refine and keep", "Ask for variations, reuse the settings of an image you like, or download it."],
];

const CONTROLS = [
  ["Aspect ratio and size", `${RATIOS.length - 1} ratios plus a custom size, from 512 px up to 2K.`],
  ["Style", `${STYLES.length - 1} looks, from photographic to watercolor.`],
  ["Model", `${MODELS.map((model) => model.name).join(", ")}: a trade-off between speed, cost and look.`],
  ["Quality", `${Object.values(QUALITIES).map((quality) => quality.label).join(", ")}: more quality means more steps and detail.`],
  ["Temperature", "From precise to wild: how far the model strays from the expected."],
  ["Guidance and steps", "How strictly the image follows the prompt, and how long it is refined."],
  ["Seed", "Lock it to repeat an image exactly, or leave it random for fresh results."],
  ["System and negative prompts", "Standing instructions for the art director, and things to keep out."],
];

const USES = [
  ["Concept art and moodboards", "Explore a dozen directions in minutes and keep the ones that spark."],
  ["Social and marketing visuals", "Banners, covers and posts in the right ratio: square, wide or vertical."],
  ["Presentations", "Illustrations that match a topic, without hunting for stock photos."],
  ["Backgrounds and textures", "Skies, landscapes and abstract art to use behind your own work."],
];

const FACTS = [
  ["Preview", "This first version is a simulation: images are drawn in your browser from your prompt. No model is called and nothing costs money; the costs shown are estimates."],
  ["Same prompt, same image", "A seed plus a prompt always gives the same picture, so you can repeat or tweak a result."],
  ["Your chat", "The conversation and settings are saved in this browser, so you can pick up where you left off."],
  ["Download", "Save any image as PNG, JPEG or WebP at the resolution you set."],
  ["Shortcuts", "Enter generates, Shift+Enter adds a line, Esc stops, and the arrow keys flip through images in full screen."],
];

const grid = (className, items) => el("div", { class: className }, ...items);

export const sections = [
  { title: "How it works", build: () => el("ol", { class: "ks-steps" }, ...STEPS.map(([title, text], index) => el("li", { class: "ks-step" },
    el("span", { class: "ks-step-num", text: String(index + 1) }),
    el("span", {}, el("strong", { text: title }), el("span", { text }))))) },
  { title: "Everything you can control", build: () => grid("ks-controls", CONTROLS.map(([title, text]) => el("div", { class: "ks-control" },
    el("strong", { text: title }), el("span", { text })))) },
  { title: "Where it fits", build: () => grid("ks-uses", USES.map(([title, text]) => el("div", { class: "ks-use" },
    el("strong", { text: title }), el("span", { text })))) },
  { title: "Good to know", build: () => el("dl", { class: "app-card-box" }, ...FACTS.map(([label, text]) =>
    el("div", { class: "app-fact" }, el("dt", { text: label }), el("dd", { text })))) },
];
