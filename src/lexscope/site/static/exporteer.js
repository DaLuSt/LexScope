// De getoonde selectie als CSV: de regels uit export/dossiers.csv, ongewijzigd, met de peildatum
// als laatste kolom, want dit bestand raakt los van de website.
import { dutchDate, make } from "./gedeeld.js";

const button = document.getElementById("exporteer");
const notice = document.getElementById("export-melding");
const address = document.getElementById("filters").dataset.index;
// Een regeleinde of scheidingsteken tussen aanhalingstekens hoort bij de regel.
const RECORD = /(?:[^"\r\n]|"[^"]*")+/g;

let selection;
let busy = false;

/** Bied de getoonde dossiers aan, gekozen met `index`. `total` is het aantal in woorden. */
export function offer(rows, total, index) {
  selection = { ids: rows.map((row) => row.id), total, index };
  button.hidden = !rows.length;
  button.textContent = `Download ${total} (CSV)`;
  if (!busy) notice.replaceChildren();
}

/** Hetzelfde kenmerk als `_mark` in build.py. */
async function mark(bytes) {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return [...digest].map((byte) => byte.toString(16).padStart(2, "0")).join("").slice(0, 12);
}

/** Het bestand, of niets als de pagina, de zoekindex en het bestand niet bij elkaar horen. */
async function create(ids, index) {
  const options = { cache: "no-cache", signal: AbortSignal.timeout(30_000) };
  const response = await fetch("export/dossiers.csv", options);
  if (!response.ok) throw new Error(`dossiers.csv: ${response.status}`);
  const bytes = await response.arrayBuffer();
  if ((await mark(bytes)) !== button.dataset.export) return null;
  if (!address.endsWith(`=${await mark(new TextEncoder().encode(index))}`)) return null;
  const [header, ...records] = new TextDecoder().decode(bytes).match(RECORD);
  const lines = new Map(records.map((record) => [record.slice(0, record.indexOf(";")), record]));
  if (!ids.every((id) => lines.has(id))) return null;
  const { peildatum } = button.dataset;
  const text = [`${header};peildatum`, ...ids.map((id) => `${lines.get(id)};${peildatum}`)];
  // De BOM en de regeleinden zijn die van dossiers.csv.
  return new Blob(["\ufeff", ...text.map((line) => `${line}\r\n`)], { type: "text/csv;charset=utf-8" });
}

function save(file) {
  const url = URL.createObjectURL(file);
  make("a", { href: url, download: `lexscope-selectie-${button.dataset.peildatum}.csv` }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

/** Ververs eerst de zoekindex, want ook op een nieuw adres kan de server nog de oude geven. */
async function reload() {
  await fetch(address, { cache: "reload" }).catch(() => {});
  location.reload();
}

button.addEventListener("click", async () => {
  if (busy) return;
  busy = true;
  button.setAttribute("aria-disabled", "true"); // Met `disabled` raakt de knop de focus kwijt.
  notice.textContent = "Het bestand wordt gemaakt …";
  const { ids, total, index } = selection;
  try {
    const file = await create(ids, index);
    if (file) {
      save(file);
      notice.textContent = `Het bestand bevat ${total}, met de gegevens van ${dutchDate(button.dataset.peildatum)}.`;
    } else {
      const again = make("button", { type: "button" }, "Laad de pagina opnieuw");
      again.addEventListener("click", reload);
      notice.replaceChildren("De gegevens zijn intussen bijgewerkt. Er is geen bestand gemaakt. ", again);
    }
  } catch (error) {
    console.error(error);
    notice.textContent = "Het bestand kon niet worden gemaakt. Probeer het opnieuw.";
  }
  busy = false;
  button.removeAttribute("aria-disabled");
});
