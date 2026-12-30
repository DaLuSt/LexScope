// Gedeeld door de pagina's Dossiers en Tijdlijn. Tekst uit de gegevens gaat altijd via
// textContent, nooit als HTML.

import texts from "./teksten-gedeeld.js";

const MONTHS = texts.months.split(" ");

/** De stukken van een tekst met `%(naam)s` ingevuld. Een waarde kan ook een element zijn, zoals een link. */
export const parts = (text, values) => text.split(/%\((\w+)\)s/).map((part, i) => (i % 2 ? values[part] : part));
export const fill = (text, values) => parts(text, values).join("");
export const number = (value) => value.toLocaleString(document.documentElement.lang);
/** Kies het enkelvoud of het meervoud, met `%(aantal)s` ingevuld. */
export const plural = (value, [one, many], values) =>
  fill(value === 1 ? one : many, { aantal: number(value), ...values });

/** Een dag, maand of jaar in woorden. */
export function dutchDate(day) {
  const [year, month, date] = day.split("-").map(Number);
  return [date, MONTHS[month - 1], year].filter(Boolean).join(" ");
}

export function make(tag, attributes = {}, ...children) {
  const element = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  element.append(...children);
  return element;
}

/** Eén regel in een lijst, zoals `entry` in onderdelen.html. */
export function entry(row, when, what, ...badges) {
  const link = make("a", { href: `dossier/${encodeURIComponent(row.id)}.html` }, row.titel);
  if (row.taal) link.lang = row.taal;
  const tag = make("span", { class: `tag ${row.herkomst}` }, row.herkomst.toUpperCase());
  return make(
    "li",
    {},
    make("p", { class: "when" }, when, " ", tag, ...badges.flatMap((badge) => [" ", badge])),
    make("h3", {}, link),
    make("p", { class: "what" }, what),
  );
}

/** Een dossier met de meest recente datum, of met `when` als de lijst op een andere datum staat. */
export function dossierEntry(row, type, when, ...badges) {
  const last = row.laatst ? fill(texts.latest, { datum: dutchDate(row.laatst) }) : texts.noDateYet;
  return entry(row, when ?? last, `${type}, ${texts.phases[row.fase]}`, ...badges);
}

/** Of een datum vaststaat. Een verwachting mag nooit een feit lijken. */
export const certainty = (expected) =>
  make("span", { class: expected ? "expected" : "fixed" }, expected ? texts.expected : texts.established);

/** De datums uit tijdlijn.json, van oud naar nieuw, met het dossier erbij. */
export function datesOf(rows, timeline, today) {
  const byId = new Map(rows.map((row) => [row.id, row]));
  // Kort na een publicatie kunnen de twee bestanden van verschillende dagen zijn.
  if (!timeline.dossiers.every((id) => byId.has(id))) throw new Error("tijdlijn: onbekend dossier");
  return timeline.gebeurtenissen.map(([day, dossier, name, expected]) => ({
    day,
    row: byId.get(timeline.dossiers[dossier]),
    name: timeline.nederlands?.includes(name) ? make("span", { lang: "nl" }, timeline.namen[name]) : timeline.namen[name],
    expected: Boolean(expected),
    ahead: day > today || (day === today && Boolean(expected)),
  }));
}

export function dateEntry({ day, row, name, expected, ahead }) {
  const badge = ahead || expected ? [certainty(expected)] : [];
  return entry(row, make("time", { datetime: day }, dutchDate(day)), name, ...badge);
}

/** Begrotingswetten staan alleen in een lijst als iemand dit type kiest. */
export const BUDGET = "begrotingswet";

/** Zeg bij een sector dat de lijst niet volledig is, en waarom een herkomst ontbreekt. */
export function explain(sectors = [], origins = [], type = "") {
  for (const note of document.querySelectorAll("#sector-uitleg [data-sectoren]")) {
    const { sectoren, nietBij } = note.dataset;
    const fits = sectoren.split(" ").some((key) => sectors.includes(key));
    // "Geen Nederlandse dossiers" gaat niet over begrotingswetten.
    const other = nietBij && (type === BUDGET || (origins.length === 1 && origins[0] === nietBij));
    note.toggleAttribute("hidden", !fits || Boolean(other));
  }
}

/** Toon een lange lijst in stukken. Het eerste stuk kan groter zijn. */
export function showList(section, items, size, render, start = size) {
  const list = section.querySelector("ol");
  const more = section.querySelector(":scope > button");
  let shown = 0;
  const next = (count) => {
    const first = shown;
    list.append(...items.slice(shown, shown + count).map(render));
    shown += count;
    more.hidden = shown >= items.length;
    return list.children[first];
  };
  list.replaceChildren();
  next(start);
  more.onclick = () => next(size).querySelector("a").focus();
}

export async function load(name, form = "json", options) {
  const response = await fetch(name, options);
  if (!response.ok) throw new Error(`${name}: ${response.status}`);
  return response[form]();
}

export function failed() {
  const link = make("a", { href: "alle-dossiers.html" }, texts.allDossiers);
  document.getElementById("aantal").replaceChildren(...parts(texts.loadFailed, { dossiers: link }));
}

/** Wat pas nodig is als iemand erom vraagt. Na een storing mag dat opnieuw, maar dan niet uit de cache. */
let cache;
export const hasFailed = () => Boolean(cache);
export function once(read) {
  let request;
  return () =>
    (request ??= read({ cache, signal: AbortSignal.timeout?.(30_000) }).catch((error) => {
      request = null;
      cache = "reload";
      throw error;
    }));
}

// Wacht zo nodig op gegevens voordat `region` verandert. De functie die je krijgt, geeft `true` als
// de lijst meteen kan verschijnen, en anders een belofte die zegt of dat na het wachten nog mag.
// `line` met het aantal houdt zijn hoogte, want anders verschuift het vakje voor oudere dossiers.
export function waiter(region, line, clear) {
  let turn = 0;
  let slow;
  const settle = () => {
    clearTimeout(slow);
    slow = null;
    line.style.minHeight = "";
    region.removeAttribute("aria-busy");
    return true;
  };
  return (work) => {
    const mine = ++turn;
    if (!work) return settle();
    region.setAttribute("aria-busy", "true");
    // Even blijft de vorige lijst staan, zodat er op een gewone verbinding niets flikkert.
    slow ??= setTimeout(() => {
      line.style.minHeight = `${line.offsetHeight}px`;
      clear();
    }, 300);
    return work.then(
      () => mine === turn && settle(),
      (error) => {
        if (mine !== turn) return false;
        console.error(error);
        clear();
        failed();
        return !settle();
      },
    );
  };
}

/** Zeg hoeveel oudere dossiers er zijn, en dat ze ontbreken zolang het vakje uit staat. */
export function mentionOlder({ ouder, type, q }) {
  if (!ouder) return;
  const part = document.getElementById("ouder");
  const [line, note] = part.querySelectorAll("span, .note");
  const { dossiers, begrotingswetten } = line.dataset;
  // Een zoekvraag kan ook over een begrotingswet gaan. Zijn alleen die ouder, noem ze dan.
  const amount = Number(type.value === BUDGET || (q?.value.trim() && dossiers === "0") ? begrotingswetten : dossiers);
  line.textContent = plural(amount, texts.older);
  part.hidden = !amount;
  note.hidden = ouder.checked;
}

// Klapt de keuzelijsten in op een smal scherm. De functie die je krijgt, zet op de knop hoeveel er
// gekozen zijn. Zo is ook ingeklapt te zien dat de lijst gefilterd is.
export function fold(form) {
  const box = form.querySelector("details");
  const [summary] = box.children;
  const none = summary.textContent;
  const narrow = matchMedia("(max-width: 40rem)");
  const fit = () => {
    box.open = !narrow.matches;
  };
  narrow.addEventListener("change", fit);
  fit();
  return () => {
    const chosen = [...box.querySelectorAll("select")].filter((list) => list.value && list.name !== "volgorde").length;
    summary.textContent = chosen ? fill(texts.filtersChosen, { aantal: number(chosen) }) : none;
  };
}

/** Zet de filters uit de URL in het formulier en geef terug wat niet bestaat. */
export function readUrl(form) {
  const wanted = new URLSearchParams(location.search);
  const unknown = [];
  for (const field of form.elements) {
    if (!field.name) continue;
    const value = wanted.get(field.name) ?? "";
    const box = field.type === "checkbox";
    if (box) field.checked = value === field.value;
    else field.value = value;
    if (value && (box ? !field.checked : field.selectedIndex === -1)) {
      if (!box) field.value = "";
      unknown.push([field.labels[0].textContent.trim(), value]);
    }
  }
  return unknown;
}

/** Meld waarden uit een link die niet bestaan. Zonder waarden verdwijnt de melding. */
export function showUnknown(values = []) {
  const notice = document.getElementById("onbekend");
  notice.hidden = !values.length;
  notice.textContent = values
    .map(([name, value]) => fill(texts.unknownValue, { filter: name, waarde: value }))
    .join(" ");
}

export function filters(form) {
  const values = [...new FormData(form)].map(([name, value]) => [name, value.trim()]);
  return Object.fromEntries(values.filter(([, value]) => value));
}

export function writeUrl(values, { push = false } = {}) {
  const query = new URLSearchParams(values).toString();
  if (query === location.search.slice(1)) return;
  history[push ? "pushState" : "replaceState"](null, "", query ? `?${query}` : location.pathname);
}
