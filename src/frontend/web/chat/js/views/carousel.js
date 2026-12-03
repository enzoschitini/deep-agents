import { el, icon } from "../ui/dom.js";

const SWIPE = 40;

/**
 * Carrossel de slides com legenda. `slides`: `[{ title, text, art }]`, onde `art()` devolve o nó da imagem.
 * Setas, pontos, teclado (← →) e arrastar com o dedo; sem rotação automática.
 */
export class Carousel {
  constructor({ slides, label = "Screens" }) {
    this.slides = slides;
    this.index = 0;
    this.track = el("div", { class: "car-track" }, ...slides.map((slide, position) => el("div", {
      class: "car-slide", role: "group", "aria-roledescription": "slide", "aria-label": `${position + 1} of ${slides.length}`,
    }, slide.art())));
    this.prev = this.arrow("Previous", "car-prev", -1);
    this.next = this.arrow("Next", "car-next", 1);
    this.title = el("h3", { class: "car-title" });
    this.text = el("p", { class: "car-text" });
    this.dots = slides.map((slide, position) => el("button", {
      type: "button", class: "car-dot", "aria-label": `Show “${slide.title}”`, onclick: () => this.go(position),
    }));
    this.node = el("section", { class: "car", "aria-roledescription": "carousel", "aria-label": label, tabindex: "0" },
      el("div", { class: "car-view" }, this.track, this.prev, this.next),
      el("div", { class: "car-foot" },
        el("div", { class: "car-caption", "aria-live": "polite" }, this.title, this.text),
        el("div", { class: "car-dots" }, ...this.dots)));
    this.node.addEventListener("keydown", (event) => {
      if (event.key === "ArrowLeft") this.go(this.index - 1);
      else if (event.key === "ArrowRight") this.go(this.index + 1);
      else return;
      event.preventDefault();
    });
    let startX = null;
    this.track.addEventListener("pointerdown", (event) => { startX = event.clientX; });
    this.track.addEventListener("pointerup", (event) => {
      if (startX !== null && Math.abs(event.clientX - startX) > SWIPE) this.go(this.index + (event.clientX < startX ? 1 : -1));
      startX = null;
    });
    this.track.addEventListener("pointercancel", () => { startX = null; });
    this.go(0);
  }

  arrow(label, className, step) {
    return el("button", { type: "button", class: `car-arrow ${className}`, "aria-label": label, title: label, onclick: () => this.go(this.index + step) },
      icon("chevron"));
  }

  go(target) {
    const count = this.slides.length;
    this.index = (target + count) % count;
    this.track.style.transform = `translateX(-${this.index * 100}%)`;
    this.track.querySelectorAll(".car-slide").forEach((slide, position) => slide.toggleAttribute("inert", position !== this.index));
    const { title, text } = this.slides[this.index];
    this.title.textContent = title;
    this.text.textContent = text;
    this.dots.forEach((dot, position) => dot.setAttribute("aria-current", String(position === this.index)));
    this.prev.hidden = this.next.hidden = count < 2;
  }
}
