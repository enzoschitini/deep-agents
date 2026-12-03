import { logger } from "../../js/core/log.js";
import { FORMATS } from "./state.js";
import { renderArt } from "./art.js";
import { artOptions } from "./simulate.js";

const log = logger("images:download");
const MAX_SIDE = 4096;

const slug = (text) => text.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "image";

function save(blob, name) {
  const url = URL.createObjectURL(blob);
  const link = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

const loadImage = (url) => new Promise((resolve, reject) => {
  const image = new Image();
  image.onload = () => resolve(image);
  image.onerror = () => reject(new Error("The image could not be rendered."));
  image.src = url;
});

/** Baixa uma imagem no formato escolhido, no tamanho em pixels em que foi gerada (limitado a 4096 de lado). */
export async function downloadImage(message, image, format = "png") {
  const [label, mime] = FORMATS[format] ?? FORMATS.png;
  const base = `${slug(message.prompt)}-${image.seed}`;
  const svg = renderArt(artOptions(message, image));
  try {
    const picture = await loadImage(`data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`);
    const shrink = Math.min(1, MAX_SIDE / Math.max(image.width, image.height));
    const canvas = Object.assign(document.createElement("canvas"), { width: Math.round(image.width * shrink), height: Math.round(image.height * shrink) });
    const context = canvas.getContext("2d");
    context.fillStyle = "#fff";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(picture, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, mime, 0.92));
    if (!blob) throw new Error("The browser could not encode the file.");
    save(blob, `${base}.${format === "jpeg" ? "jpg" : format}`);
    return label;
  } catch (error) {
    log.error("exportação raster falhou, salvando SVG", error);
    save(new Blob([svg], { type: "image/svg+xml" }), `${base}.svg`);
    return "SVG";
  }
}
