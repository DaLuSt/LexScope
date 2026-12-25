// De getoonde selectie als CSV. Vorm, kolommen en bescherming tegen formules zijn gelijk aan die van
// export/dossiers.csv (exports.py), voor zover de zoekindex de gegevens heeft; een test vergelijkt ze.
// Daar komt de peildatum bij, want dit bestand raakt los van de website.

const LICENCES = { nl: "CC0 1.0", eu: "CC BY 4.0, © Europese Unie" };
const FORBIDDEN = /[^\t\n\r\x20-\ud7ff\ue000-\ufffd\u{10000}-\u{10ffff}]/gu;

const columns = (row, day) => ({
  id: row.id,
  herkomst: row.herkomst,
  type: row.type,
  taal: row.taal ?? "nl",
  // Is de titel in de lijst ingekort, dan staat de hele titel vooraan bij de andere titels.
  korte_titel: row.titel.endsWith(" …") ? row.ook[0] : row.titel,
  fase: row.fase,
  lexscope: new URL(`dossier/${encodeURIComponent(row.id)}.html`, location.href).href,
  licentie: LICENCES[row.herkomst],
  peildatum: day,
});

/** Eén regel tekst. Een `'` ervoor voorkomt dat een rekenprogramma er een formule van maakt. */
function cell(value) {
  let text = value.replace(FORBIDDEN, "").replace(/[\s\x85]+/g, " ").trim();
  if (/^[=+\-@＝＋－＠]/.test(text)) text = `'${text}`;
  return /[;"]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

export function download(rows, day) {
  const lines = rows.map((row) => columns(row, day));
  const text = [Object.keys(lines[0]), ...lines.map(Object.values)]
    .map((values) => `${values.map(cell).join(";")}\r\n`)
    .join("");
  // Met een BOM, zodat Excel de tekens goed leest.
  const url = URL.createObjectURL(new Blob(["\ufeff", text], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `lexscope-selectie-${day}.csv`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
