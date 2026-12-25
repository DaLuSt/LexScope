import { offer } from "./exporteer.js";
import {
  BUDGET, dossierEntry, explain, failed, filters, load, make, readUrl, showList, showUnknown, writeUrl,
} from "./gedeeld.js";

const form = document.getElementById("filters");
const budgets = document.getElementById("begrotingen");
const count = document.getElementById("aantal");
const results = document.getElementById("resultaten");

const plain = (text) =>
  text.replace(/[‘’ʼ´`]/g, "'").normalize("NFKD").toLowerCase().replace(/\p{M}/gu, "").replace(/\p{Pd}/gu, "-");
/** Alleen letters en cijfers. "COM(2021) 206 final" en "COM(2021)0206" zijn hetzelfde nummer. */
const compact = (text) =>
  plain(text)
    .replace(/^\s*com\W*(\d{4})\W*0*(\d+)(\s*(final|definitief|def\.?))?\s*$/, "com$1$2")
    .replace(/[^a-z0-9]/g, "");

/** Een nummer zoals mensen het schrijven, bijvoorbeeld "Kamerstuk 36 777, nr. 3" of "Stb. 2026, nr. 12". */
function wantedNumber(query) {
  const text = plain(query)
    .replace(/^\W*(kamerstuk(ken)?( ii?)?|dossier|zaak|document|celex)(-?nummer|-?nr)?\b\W*/, "")
    .replace(/^\W*(staatsblad|stb)\b/, "stb")
    .trim();
  // Een Kamerstuk heeft vijf cijfers, en bij een begroting ook letters, zoals "36 800 XV". Het
  // vergaderjaar ervoor en het stuknummer erna tellen niet mee.
  const paper = text.match(/^(?:\d{4}[/-]\d{2,4}\W+)?(\d{2}[ .]?\d{3}(?:[ -]?(?!nr\b)[a-z]{1,5}\b)?)(?:\W*\(?r\d{4}\)?)?(?:,?\s*nr\b\W*\w+|-\d+)?\W*$/);
  return compact(paper ? paper[1] : text.replace(/\bnr\b/, ""));
}

/** Alle woorden moeten voorkomen, of de hele zoekvraag is (het begin van) een nummer. */
function search(row, query) {
  const number = wantedNumber(query);
  if (number.length > 2 && /\d/.test(number) && row.codes.some((code) => code.startsWith(number))) {
    return true;
  }
  // Aanhalingstekens en leestekens rond een woord horen niet bij de zoekvraag.
  const words = plain(query).split(/\s+/).map((word) => word.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, ""));
  return words.some(Boolean) && words.every((word) => row.text.includes(word));
}

function matches(row, { q, lijst, sector, ...exact }) {
  return (
    (exact.type || row.type !== BUDGET) &&
    Object.entries(exact).every(([name, value]) => row[name] === value) &&
    (!lijst || row.lijst.includes(lijst)) &&
    (!sector || (row.sector ?? ["onbekend"]).includes(sector)) &&
    (!q || search(row, q))
  );
}

/** Zeg bij een zoekvraag hoeveel begrotingswetten er ook zijn. Die staan niet in de lijst. */
function mention(number, others, choose) {
  const verb = others ? "Ook" : "Wel";
  const text = number ? `${verb} ${number} ${number === 1 ? "begrotingswet" : "begrotingswetten"} gevonden.` : "";
  // Verandert er niets, dan blijft de melding staan. Anders leest een schermlezer haar opnieuw voor.
  if ((budgets.querySelector("span")?.textContent ?? "") === text) return;
  const button = make("button", { type: "button" }, "Toon begrotingswetten");
  button.addEventListener("click", choose);
  budgets.replaceChildren(...(text ? [make("p", { class: "notice" }, make("span", {}, text), " ", button)] : []));
}

try {
  const index = await load(form.dataset.index, "text");
  const rows = JSON.parse(index);
  for (const row of rows) {
    row.codes = row.nummers.map(compact);
    row.text = plain([row.titel, ...(row.ook ?? []), ...row.nummers].join(" "));
  }

  const show = (start) => {
    const wanted = filters(form);
    const found = rows.filter((row) => matches(row, wanted));
    explain([wanted.sector], wanted.herkomst && [wanted.herkomst], wanted.type);
    if (wanted.q) {
      // Wie "stb-2026-3" zoekt, ziet die eerst en stb-2026-30 daarna.
      const number = wantedNumber(wanted.q);
      const exact = (row) => Number(row.codes.includes(number));
      found.sort((a, b) => exact(b) - exact(a));
    }
    const total = found.length === 1 ? "1 dossier" : `${found.length.toLocaleString("nl")} dossiers`;
    count.textContent = found.length ? total : "Geen dossiers gevonden. Pas je zoekvraag of filters aan.";
    offer(found, total, index);
    const hidden = wanted.q && !wanted.type ? rows.filter((row) => matches(row, { ...wanted, type: BUDGET })) : [];
    mention(hidden.length, found.length, () => {
      form.elements.type.value = BUDGET;
      update(true);
      results.querySelector("li a").focus();
    });
    const render = (row) => dossierEntry(row, form.querySelector(`#type [value="${row.type}"]`).text);
    showList(results, found, 50, render, start);
  };
  /** Wie terugkomt van een dossier, ziet evenveel rijen op dezelfde plek. */
  const restore = () => {
    showUnknown(readUrl(form));
    show(history.state?.rows);
    if (history.state) scrollTo(0, history.state.top);
  };
  const update = (push) => {
    writeUrl(filters(form), { push });
    showUnknown();
    show();
  };

  form.hidden = false;
  restore();
  results.addEventListener("click", (event) => {
    if (!event.target.closest("a")) return;
    history.replaceState({ rows: results.querySelectorAll("li").length, top: scrollY }, "");
  });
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
  addEventListener("popstate", restore);
} catch (error) {
  failed();
  throw error;
}
