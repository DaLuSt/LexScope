// De knop om de getoonde selectie te downloaden. bestand.js maakt het bestand.
import { dutchDate, fill, make } from "./gedeeld.js";
import texts from "./teksten-dossiers.js";

const button = document.getElementById("exporteer");
const notice = document.getElementById("export-melding");

let selection;
let busy = false;

/** Bied de getoonde dossiers aan. `total` is het aantal in woorden, `sources` adres en inhoud van de gegevens. */
export function offer(rows, total, sources) {
  selection = { ids: rows.map((row) => row.id), total, sources };
  button.hidden = !rows.length;
  button.textContent = fill(texts.download, { dossiers: total });
  if (!busy) notice.replaceChildren();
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
    // Pas nodig als iemand erom vraagt.
    const { create, save } = await import("./bestand.js");
    const file = await create(ids, sources, button.dataset);
    if (file) {
      save(file, button.dataset);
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
