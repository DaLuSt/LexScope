// De getoonde selectie als CSV: de regels uit export/dossiers.csv, ongewijzigd, met de peildatum
// als laatste kolom, want dit bestand raakt los van de website. Alle talen delen dat bestand.
import { make } from "./gedeeld.js";

// Een regeleinde of scheidingsteken tussen aanhalingstekens hoort bij de regel.
const RECORD = /(?:[^"\r\n]|"[^"]*")+/g;

/** Hetzelfde kenmerk als `_mark` in build.py. */
async function mark(bytes) {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return [...digest].map((byte) => byte.toString(16).padStart(2, "0")).join("").slice(0, 12);
}

/** Het bestand, of niets als de pagina, de gegevens en het bestand niet bij elkaar horen. */
export async function create(ids, sources, { export: expected, peildatum }) {
  const options = { cache: "no-cache", signal: AbortSignal.timeout?.(30_000) };
  const home = document.documentElement.lang === "nl" ? "" : "../";
  const response = await fetch(`${home}export/dossiers.csv`, options);
  if (!response.ok) throw new Error(`dossiers.csv: ${response.status}`);
  const bytes = await response.arrayBuffer();
  if ((await mark(bytes)) !== expected) return null;
  for (const [address, content] of sources) {
    if (!address.endsWith(`=${await mark(new TextEncoder().encode(content))}`)) return null;
  }
  const [header, ...records] = new TextDecoder().decode(bytes).match(RECORD);
  const lines = new Map(records.map((record) => [record.slice(0, record.indexOf(";")), record]));
  if (!ids.every((id) => lines.has(id))) return null;
  const text = [`${header};peildatum`, ...ids.map((id) => `${lines.get(id)};${peildatum}`)];
  // De BOM en de regeleinden zijn die van dossiers.csv.
  return new Blob(["\ufeff", ...text.map((line) => `${line}\r\n`)], { type: "text/csv;charset=utf-8" });
}

export function save(file, { peildatum }) {
  const url = URL.createObjectURL(file);
  make("a", { href: url, download: `lexscope-selectie-${peildatum}.csv` }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
