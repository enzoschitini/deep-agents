import { el } from "./dom.js";

export function group(title, ...rows) {
  return el("section", { class: "set-group" }, title && el("h2", { text: title }), ...rows);
}

export function row(label, hint, control, { stacked = false, labelFor } = {}) {
  const text = el("div", { class: "set-text" },
    el(labelFor ? "label" : "div", { class: "set-label", text: label, for: labelFor }),
    hint && el("p", { class: "set-hint", text: hint }));
  return el("div", { class: stacked ? "set-row stacked" : "set-row" }, text, el("div", { class: "set-control" }, control));
}

export function toggle(label, checked, onChange) {
  const input = el("input", { type: "checkbox", role: "switch", "aria-label": label });
  input.checked = checked;
  input.addEventListener("change", () => onChange(input.checked));
  return el("span", { class: "switch" }, input, el("span", { class: "switch-track", "aria-hidden": "true" }));
}

export function segmented(label, options, value, onChange) {
  const node = el("div", { class: "segmented", role: "radiogroup", "aria-label": label });
  const buttons = options.map(([key, text]) => el("button", {
    type: "button", role: "radio", text, "data-value": key, "aria-checked": String(key === value),
    onclick: () => {
      for (const button of buttons) button.setAttribute("aria-checked", String(button.dataset.value === key));
      onChange(key);
    },
  }));
  node.append(...buttons);
  return node;
}

export function choices(label, options, value, preview, onChange) {
  const node = el("div", { class: "choices", role: "radiogroup", "aria-label": label });
  const buttons = options.map(([key, text]) => el("button", {
    type: "button", class: "choice", role: "radio", "data-value": key, "aria-checked": String(key === value),
    onclick: () => {
      for (const button of buttons) button.setAttribute("aria-checked", String(button.dataset.value === key));
      onChange(key);
    },
  }, preview(key), el("span", { class: "choice-name", text })));
  node.append(...buttons);
  return node;
}
