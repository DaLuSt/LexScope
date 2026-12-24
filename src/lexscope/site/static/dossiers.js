import { dutchDate, entry, failed, filters, load, readUrl, showList, writeUrl } from "./gedeeld.js";

const form = document.getElementById("filters");
const count = document.getElementById("aantal");

const plain = (text) => text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
/** Alleen letters en cijfers. "COM(2021) 206 final" en "COM(2021)0206" zijn hetzelfde nummer. */
const compact = (text) =>
  plain(text)
    .replace(/^\s*com\W*(\d{4})\W*0*(\d+)(\s*(final|definitief|def\.?))?\s*$/, "com$1$2")
    .replace(/[^a-z0-9]/g, "");

/** Alle woorden moeten voorkomen, of de hele zoekvraag is (het begin van) een nummer. */
function search(row, query) {
  const number = compact(query);
  if (number.length > 2 && /\d/.test(number) && row.codes.some((code) => code.startsWith(number))) {
    return true;
  }
  return plain(query).split(/\s+/).filter(Boolean).every((word) => row.text.includes(word));
}

function matches(row, { q, lijst, ...exact }) {
  return (
    Object.entries(exact).every(([name, value]) => row[name] === value) &&
    (!lijst || row.lijst.includes(lijst)) &&
    (!q || search(row, q))
  );
}

try {
  const rows = await load("zoekindex.json");
  for (const row of rows) {
    row.codes = row.nummers.map(compact);
    row.text = plain([row.titel, ...(row.ook ?? []), ...row.nummers].join(" "));
  }

  const show = () => {
    const wanted = filters(form);
    const found = rows.filter((row) => matches(row, wanted));
    if (wanted.q) {
      // Wie "stb-2026-3" zoekt, ziet die eerst en stb-2026-30 daarna.
      const exact = (row) => Number(row.codes.includes(compact(wanted.q)));
      found.sort((a, b) => exact(b) - exact(a));
    }
    const total = found.length === 1 ? "1 dossier" : `${found.length.toLocaleString("nl")} dossiers`;
    count.textContent = found.length ? total : "Geen dossiers gevonden. Pas je zoekvraag of filters aan.";
    showList(document.getElementById("resultaten"), found, 50, (row) => {
      const last = row.laatst ? `Meest recent: ${dutchDate(row.laatst)}` : "Nog geen datum bereikt";
      return entry(row, last, `${form.querySelector(`#type [value="${row.type}"]`).text}, ${row.fase}`);
    });
  };
  const update = (push) => {
    writeUrl(filters(form), { push });
    show();
  };

  readUrl(form);
  form.hidden = false;
  show();
  let wait;
  form.elements.q.addEventListener("input", () => {
    clearTimeout(wait);
    wait = setTimeout(update, 150);
  });
  form.addEventListener("change", (event) => event.target.name !== "q" && update(true));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    update();
  });
  form.addEventListener("reset", () => setTimeout(() => update(true)));
  addEventListener("popstate", () => {
    readUrl(form);
    show();
  });
} catch (error) {
  failed();
  throw error;
}
