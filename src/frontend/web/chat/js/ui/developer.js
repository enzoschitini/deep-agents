import { el } from "./dom.js";

const LINKEDIN = "https://www.linkedin.com/in/enzoschitini/";

/** Cartão do desenvolvedor: foto, nome e cargo; o cartão inteiro leva ao LinkedIn. */
export function developerCard() {
  return el("a", {
    class: "developer", href: LINKEDIN, target: "_blank", rel: "noopener noreferrer",
    "aria-label": "Enzo Schitini, AI Engineer and project developer, on LinkedIn",
  },
    el("img", { class: "developer-photo", src: "assets/profile.jpg", alt: "", width: "44", height: "44" }),
    el("span", { class: "developer-text" },
      el("strong", { text: "Enzo Schitini" }),
      el("span", { text: "AI Engineer · Project developer" }),
    ),
  );
}
