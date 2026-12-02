/** Applica l'aspetto salvato prima del primo disegno, per evitare il lampo del tema o del carattere sbagliato. */
(() => {
  const allowed = { theme: ["light", "dark"], font: ["sans", "system"], size: ["small", "large"] };
  for (const [name, values] of Object.entries(allowed)) {
    try {
      const value = JSON.parse(localStorage.getItem(`deep-agents:${name}`));
      if (values.includes(value)) document.documentElement.dataset[name] = value;
    } catch (error) {
      console.error(`[deep-agents:theme] preferenza ${name} non leggibile`, error);
    }
  }
})();
