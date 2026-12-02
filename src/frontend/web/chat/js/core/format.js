const decimal = (value, digits) => value.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: digits });

export const count = (value) => Number(value || 0).toLocaleString("en-US", { useGrouping: "always" });

export function tokens(value) {
  const number = Number(value || 0);
  if (number >= 1e6) return `${decimal(number / 1e6, 2)} M`;
  if (number >= 1e4) return `${decimal(number / 1e3, 1)} k`;
  return count(number);
}

export function cost(value) {
  if (value === null || value === undefined) return "—";
  const digits = value === 0 || value >= 0.1 ? 2 : 4;
  return `$${value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}

export const seconds = (value) => (value === null || value === undefined ? "—" : `${decimal(value, 1)} s`);

export function bytes(value) {
  const number = Number(value || 0);
  if (number >= 1024 * 1024) return `${decimal(number / 1024 / 1024, 1)} MB`;
  if (number >= 1024) return `${decimal(number / 1024, 1)} KB`;
  return `${count(number)} B`;
}
