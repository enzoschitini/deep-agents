/** Applica il tema salvato prima del primo disegno, per evitare il lampo del tema sbagliato. */
(() => {
  try {
    const mode = JSON.parse(localStorage.getItem("deep-agents:theme"));
    if (mode === "light" || mode === "dark") document.documentElement.dataset.theme = mode;
  } catch (error) {
    console.error("[deep-agents:theme] preferenza non leggibile", error);
  }
})();
