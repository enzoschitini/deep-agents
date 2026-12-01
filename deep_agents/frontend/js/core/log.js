/** Registro dell'interfaccia: gli errori si vedono sempre, le informazioni solo con `?debug=1` nell'indirizzo. */
export const DEBUG = new URLSearchParams(globalThis.location?.search ?? "").has("debug");

export function logger(scope) {
  const prefix = `[deep-agents:${scope}]`;
  return {
    info: (...args) => { if (DEBUG) console.info(prefix, ...args); },
    error: (...args) => console.error(prefix, ...args),
  };
}
