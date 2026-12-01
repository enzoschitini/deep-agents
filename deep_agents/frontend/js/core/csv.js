const DELIMITERS = [";", ",", "\t", "|"];

function detect(text) {
  const header = text.slice(0, text.indexOf("\n") + 1 || text.length).replace(/"[^"]*"/g, "");
  const occurrences = (mark) => header.split(mark).length - 1;
  return DELIMITERS.reduce((best, mark) => (occurrences(mark) > occurrences(best) ? mark : best), ",");
}

export function parseCsv(source, maxRows = Infinity) {
  const text = String(source ?? "").replace(/^﻿/, "");
  const delimiter = detect(text);
  const rows = [];
  let row = [];
  let cell = "";
  let quoted = false;
  let truncated = false;
  const endRow = () => {
    row.push(cell);
    if (row.length > 1 || row[0] !== "") rows.push(row);
    row = [];
    cell = "";
  };
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') {
        cell += '"';
        i += 1;
      } else if (char === '"') quoted = false;
      else cell += char;
    } else if (char === '"' && cell === "") quoted = true;
    else if (char === delimiter) {
      row.push(cell);
      cell = "";
    } else if (char === "\n") {
      endRow();
      if (rows.length > maxRows) {
        truncated = true;
        break;
      }
    } else if (char !== "\r") cell += char;
  }
  if (!truncated && (cell !== "" || row.length)) endRow();
  truncated = truncated || rows.length > maxRows;
  return { rows: rows.slice(0, maxRows), truncated };
}
