// De keuze blijft in de browser. Daarom staat ze niet in een formulier, dat haar in een adres kan
// zetten, en haalt de pagina altijd dezelfde bestanden op, wat er ook gekozen is.
import { BUDGET, dateEntry, datesOf, dossierEntry, explain, failed, load, make, showList } from "./gedeeld.js";

const KEY = "lexscope-overzicht";
const LARGEST = 10_000; // Bytes. Een volledige keuze is veel kleiner.
const panel = document.getElementById("keuze");
const notice = document.getElementById("melding");
const warning = document.getElementById("niet-bewaard");
const count = document.getElementById("aantal");
const tip = document.getElementById("tip");
const adjust = document.getElementById("aanpassen");
const [download, clear] = panel.querySelectorAll("button");
const { index, tijdlijn, vandaag, sinds } = panel.dataset;
const groups = new Map(
  [...panel.querySelectorAll("fieldset")].map((group) => [group.dataset.groep, [...group.querySelectorAll("input")]]),
);
const boxes = [...groups.values()].flat();
const nameOf = (box) => box.labels[0].textContent.trim();
const number = (value) => value.toLocaleString("nl");
const amount = (value, one, many) => `${number(value)} ${value === 1 ? one : many}`;

/** Per groep wat is aangevinkt. Een groep zonder keuze staat er niet in. */
function chosen() {
  const all = [...groups].map(([group, items]) => [group, items.filter((box) => box.checked).map((box) => box.value)]);
  return Object.fromEntries(all.filter(([, values]) => values.length));
}

/** Zoek de vakjes bij een bewaarde keuze. Die kan van alles bevatten: tel wat hier niet bestaat. */
function parse(text) {
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    // Geen JSON is hetzelfde als een bestand zonder keuze.
  }
  const known = new Set();
  let unknown = 0;
  for (const [group, values] of Object.entries(data ?? {})) {
    const items = Array.isArray(values) && groups.get(group);
    if (!items) unknown += 1;
    else {
      for (const value of values) {
        const box = items.find((item) => item.value === value);
        if (box) known.add(box);
        else unknown += 1;
      }
    }
  }
  return { known, unknown };
}

function stored() {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

let saved = stored(); // Wat er staat, voor zover dit tabblad weet.

/** Bewaar de keuze. Lukt dat niet, dan werkt de pagina ook, maar staat er wat er dan gebeurt. */
function keep() {
  const text = JSON.stringify(chosen());
  const wanted = text === "{}" ? null : text;
  try {
    if (wanted === saved) return (warning.hidden = true);
    if (wanted === null) localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, wanted);
    saved = wanted;
  } catch {
    // Dan staat er nog wat er stond.
  }
  warning.hidden = saved === wanted;
  if (saved === null) warning.textContent = "Je browser bewaart je keuze niet. De pagina werkt wel, maar bij het sluiten verdwijnt je keuze.";
  else if (wanted === null) warning.textContent = "Je browser kon je bewaarde keuze niet wissen. Bij een volgend bezoek staat die er weer.";
  else warning.textContent = "Je browser kon deze keuze niet bewaren. Bij een volgend bezoek staat je vorige keuze er weer.";
  return warning.hidden;
}

let show = () => {}; // Tot de gegevens er zijn.

function update() {
  const choice = chosen();
  const picked = boxes.filter((box) => box.checked);
  document.getElementById("gekozen").replaceChildren(...picked.map((box) => make("li", {}, nameOf(box))));
  download.hidden = clear.hidden = !picked.length;
  // Met elke sector én "Geen sector bekend" ontbreekt er niets.
  const everything = choice.sector?.length === groups.get("sector").length;
  explain(everything ? [] : choice.sector, choice.herkomst);
  show(choice);
}

function select(wanted) {
  for (const box of boxes) box.checked = wanted.has(box);
  if (!wanted.size) adjust.open = true;
  update();
}

/** Neem over wat een ander tabblad bewaarde. Schrijf hier niets, anders blijven tabbladen op elkaar reageren. */
function follow() {
  const text = stored();
  if (text === saved) return;
  saved = text;
  const { known, unknown } = parse(text);
  select(known);
  warning.hidden = true;
  notice.textContent = known.size
    ? `Je keuze is elders aangepast en hier overgenomen.${rest(unknown, "je bewaarde keuze")}`
    : "Je keuze is elders gewist.";
}

const rest = (unknown, where) =>
  unknown
    ? ` ${amount(unknown, "waarde", "waarden")} uit ${where} kent LexScope niet. Die ${unknown === 1 ? "is" : "zijn"} niet overgenomen.`
    : "";

async function restore(file) {
  if (file.size > LARGEST) return "Dit bestand is te groot voor een keuze. Er is niets veranderd.";
  const { known, unknown } = parse(await file.text());
  if (!known.size) return "Dit bestand bevat geen keuze die LexScope kent. Er is niets veranderd.";
  select(known);
  keep();
  return `Je keuze uit het bestand is overgenomen.${rest(unknown, "het bestand")}`;
}

/** Een lijst die leeg kan zijn: dan staat dat er in woorden. */
function fill(id, items, size, render, text) {
  const section = document.getElementById(id);
  section.hidden = false;
  section.querySelector(".note").textContent = text;
  showList(section, items, size, render);
}

function overview(rows, dates) {
  const sections = document.querySelectorAll("#recent, #komend, #lopend");
  const typeName = (type) => nameOf(groups.get("type").find((box) => box.value === type));
  const active = (row) => row.lijst.includes("actief");
  const fits = (row, choice) =>
    Object.entries(choice).every(([group, values]) =>
      [row[group] ?? "onbekend"].flat().some((value) => values.includes(value)),
    );
  // Zijn er Nederlandse voorstellen die alleen door de gekozen sectoren buiten beeld blijven?
  const missed = (choice) =>
    choice.sector &&
    !choice.sector.includes("onbekend") &&
    rows.some((row) => row.herkomst === "nl" && active(row) && fits(row, { ...choice, sector: ["onbekend"] }));
  return (choice) => {
    for (const section of sections) section.hidden = true;
    tip.hidden = !missed(choice);
    if (!Object.keys(choice).length) {
      count.textContent = "Kies een sector, herkomst of type. Dan zie je hier wat daarbij hoort.";
      return;
    }
    const found = rows.filter((row) => fits(row, choice));
    count.textContent = found.length
      ? `${amount(found.length, "dossier past", "dossiers passen")} bij je keuze.`
      : "Geen dossiers bij deze keuze.";
    if (!found.length) return;

    const chosenDates = dates.filter(({ row }) => fits(row, choice));
    const recent = chosenDates.filter(({ day, ahead }) => !ahead && day >= sinds).reverse();
    const coming = chosenDates.filter(({ ahead }) => ahead);
    const expected = coming.filter((item) => item.expected).length;
    const running = found.filter(active);
    const lately = recent.length ? amount(recent.length, "belangrijke datum", "belangrijke datums") : "Geen belangrijke datums";
    fill("recent", recent, 10, dateEntry, `${lately} in de afgelopen ${panel.dataset.dagen} dagen.`);
    fill("komend", coming, 10, dateEntry, coming.length
      ? `${amount(coming.length, "datum", "datums")}${expected ? `, waarvan ${number(expected)} verwacht` : ""}.`
      : "Geen datums bekend.");
    fill("lopend", running, 10, (row) => dossierEntry(row, typeName(row.type)), running.length
      ? `${amount(running.length, "dossier", "dossiers")}, nog zonder bevestigde publicatie.`
      : "Geen dossiers zonder bevestigde publicatie.");
  };
}

panel.hidden = false;
const before = saved;
const { known, unknown } = parse(before);
select(known);
const kept = keep();
if (before !== null && !known.size) notice.textContent = `De bewaarde keuze was niet te lezen${kept ? " en is gewist" : ""}.`;
else notice.textContent = rest(unknown, "je bewaarde keuze").trim();

panel.addEventListener("change", async ({ target }) => {
  if (target.type === "checkbox") {
    notice.replaceChildren();
    keep();
    update();
  } else if (target.files.length) {
    const [file] = target.files;
    notice.textContent = await restore(file).catch(() => "Het bestand was niet te lezen. Er is niets veranderd.");
    target.value = ""; // Anders kan hetzelfde bestand niet nog een keer.
  }
});
download.addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(chosen())], { type: "application/json" }));
  make("a", { href: url, download: "lexscope-mijn-overzicht.json" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
});
clear.addEventListener("click", () => {
  select(new Set());
  notice.textContent = keep() ? "Je keuze is gewist." : "Alle vinkjes staan uit.";
  document.getElementById("keuze-kop").focus(); // De knop zelf verdwijnt.
});
addEventListener("storage", follow);
// Met de terugknop kan de browser de pagina tonen zoals ze was, zonder dit bestand opnieuw te draaien.
addEventListener("pageshow", ({ persisted }) => persisted && follow());

try {
  const [rows, timeline] = await Promise.all([load(index), load(tijdlijn)]);
  // Begrotingswetten doen hier niet mee, net als in de cijfers en de tijdlijn.
  const others = rows.filter((row) => row.type !== BUDGET);
  show = overview(others, datesOf(others, timeline, vandaag));
  show(chosen());
} catch (error) {
  failed();
  throw error;
}
