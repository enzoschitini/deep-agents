import { logger } from "../js/core/log.js";

const log = logger("apps");

/** Telas das aplicações: uma pasta por aplicação em `apps/<id>/`, com `workspace.js` (classe padrão) e seu `.css`. */
const WORKSPACES = {
  parser: { script: () => import("./parser/workspace.js"), style: new URL("./parser/parser.css", import.meta.url).href },
};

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
