// De getoonde selectie als CSV: de regels uit export/dossiers.csv, ongewijzigd, met de peildatum
// als laatste kolom, want dit bestand raakt los van de website. Alle talen delen dat bestand.
import { dutchDate, fill, make } from "./gedeeld.js";
import texts from "./teksten-dossiers.js";

const button = document.getElementById("exporteer");
const notice = document.getElementById("export-melding");
// Een regeleinde of scheidingsteken tussen aanhalingstekens hoort bij de regel.
const RECORD = /(?:[^"\r\n]|"[^"]*")+/g;

let selection;
let busy = false;

/** Bied de getoonde dossiers aan. `total` is het aantal in woorden, `sources` adres en inhoud van de gegevens. */
export function offer(rows, total, sources) {
  selection = { ids: rows.map((row) => row.id), total, sources };
  button.hidden = !rows.length;
  button.textContent = fill(texts.download, { dossiers: total });
  if (!busy) notice.replaceChildren();
}

/** Hetzelfde kenmerk als `_mark` in build.py. */
async function mark(bytes) {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return [...digest].map((byte) => byte.toString(16).padStart(2, "0")).join("").slice(0, 12);
}

/** Het bestand, of niets als de pagina, de gegevens en het bestand niet bij elkaar horen. */
async function create(ids, sources) {
  const options = { cache: "no-cache", signal: AbortSignal.timeout?.(30_000) };
  const home = document.documentElement.lang === "nl" ? "" : "../";
  const response = await fetch(`${home}export/dossiers.csv`, options);
  if (!response.ok) throw new Error(`dossiers.csv: ${response.status}`);
  const bytes = await response.arrayBuffer();
  if ((await mark(bytes)) !== button.dataset.export) return null;
  for (const [address, content] of sources) {
    if (!address.endsWith(`=${await mark(new TextEncoder().encode(content))}`)) return null;
  }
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

/** Ververs eerst de gegevens, want ook op een nieuw adres kan de server nog de oude geven. */
async function reload(sources) {
  await Promise.all(sources.map(([address]) => fetch(address, { cache: "reload" }).catch(() => {})));
  location.reload();
}

button.addEventListener("click", async () => {
  if (busy) return;
  busy = true;
  // Met `disabled` raakt de knop de focus kwijt.
  button.setAttribute("aria-disabled", "true");
  notice.textContent = texts.downloadBusy;
  const { ids, total, sources } = selection;
  try {
    const file = await create(ids, sources);
    if (file) {
      save(file);
      notice.textContent = fill(texts.downloadDone, { dossiers: total, datum: dutchDate(button.dataset.peildatum) });
    } else {
      const again = make("button", { type: "button" }, texts.reload);
      again.addEventListener("click", () => reload(sources));
      notice.replaceChildren(`${texts.downloadOutdated} `, again);
    }
  } catch (error) {
    console.error(error);
    notice.textContent = texts.downloadFailed;
  }
  busy = false;
  button.removeAttribute("aria-disabled");
});
