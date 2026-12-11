import { logger } from "../js/core/log.js";

const log = logger("apps");

/** Telas das aplicações: uma pasta por aplicação em `apps/<id>/`, com `workspace.js` (classe padrão) e seu `.css`. */
const WORKSPACES = {
  parser: { script: () => import("./parser/workspace.js"), style: new URL("./parser/parser.css", import.meta.url).href },
  images: { script: () => import("./images/workspace.js"), style: new URL("./images/images.css", import.meta.url).href },
  content: { script: () => import("./content/workspace.js"), style: new URL("./content/content.css", import.meta.url).href },
};

/** Vitrine na página da aplicação (carrossel e blocos de detalhes): `showcase.js` + `showcase.css` na mesma pasta. */
const SHOWCASES = {
  parser: { script: () => import("./parser/showcase.js"), style: new URL("./parser/showcase.css", import.meta.url).href },
  images: { script: () => import("./images/showcase.js"), style: new URL("./images/showcase.css", import.meta.url).href },
  content: { script: () => import("./content/showcase.js"), style: new URL("./content/showcase.css", import.meta.url).href },
};

/** Aplicações que ainda são só uma prévia (front-end simulado, sem backend). Ao ganhar função de verdade, sai daqui. */
const PREVIEWS = new Set(["images", "content"]);

export const isPreview = (id) => PREVIEWS.has(id);

export const hasWorkspace = (id) => id in WORKSPACES;

function loadStyle(href) {
  if ([...document.styleSheets].some((sheet) => sheet.href === href) || document.querySelector(`link[href="${href}"]`)) return Promise.resolve();
  return new Promise((resolve) => {
    const link = Object.assign(document.createElement("link"), { rel: "stylesheet", href });
    link.onload = link.onerror = () => resolve();
    document.head.append(link);
  });
}

/** Carrega o código e o estilo da tela da aplicação; devolve a classe ou `null` se não existir/falhar. */
export async function loadWorkspace(id) {
  const entry = WORKSPACES[id];
  if (!entry) return null;
  try {
    const [module] = await Promise.all([entry.script(), loadStyle(entry.style)]);
    return module.default;
  } catch (error) {
    log.error("tela da aplicação não carregada", id, error);
    return null;
  }
}

/** Carrega a vitrine da aplicação (`{ slides, sections }`); `null` se ela não tiver uma ou se falhar. */
export async function loadShowcase(id) {
  const entry = SHOWCASES[id];
  if (!entry) return null;
  try {
    const [module] = await Promise.all([entry.script(), loadStyle(entry.style)]);
    return module;
  } catch (error) {
    log.error("vitrine da aplicação não carregada", id, error);
    return null;
  }
}
