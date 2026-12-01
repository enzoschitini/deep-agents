import { logger } from "./log.js";

const log = logger("avatar");
const SIZE = 128;
const MAX_BYTES = 10 * 1024 * 1024;
const TYPES = ["image/png", "image/jpeg", "image/webp", "image/gif"];

/** Foto del profilo di questo browser. Riceve le preferenze; `set` accetta un file immagine e lo riduce a un quadrato. */
export class ProfilePhoto {
  constructor(prefs) {
    this.prefs = prefs;
  }

  get() {
    const value = this.prefs.get("photo", "");
    return typeof value === "string" && value.startsWith("data:image/") ? value : "";
  }

  async set(file) {
    if (!TYPES.includes(file.type)) throw new Error("Scegli un'immagine PNG, JPEG, WebP o GIF.");
    if (file.size > MAX_BYTES) throw new Error("L'immagine supera i 10 MB.");
    try {
      this.prefs.set("photo", await this.shrink(file));
    } catch (error) {
      log.error("immagine non leggibile", error);
      throw new Error("Non riesco a leggere questa immagine.");
    }
  }

  async shrink(file) {
    const bitmap = await createImageBitmap(file);
    const side = Math.min(bitmap.width, bitmap.height);
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = SIZE;
    const context = canvas.getContext("2d");
    context.imageSmoothingQuality = "high";
    context.drawImage(bitmap, (bitmap.width - side) / 2, (bitmap.height - side) / 2, side, side, 0, 0, SIZE, SIZE);
    bitmap.close();
    return canvas.toDataURL("image/webp", 0.9);
  }

  remove() {
    this.prefs.set("photo", "");
  }
}
