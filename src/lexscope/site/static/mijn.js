// De keuze blijft in de browser. Daarom staat ze niet in een formulier, dat haar in een adres kan
// zetten, en haalt de pagina altijd dezelfde bestanden op, wat er ook gekozen is.
import { dateEntry, datesOf, dossierEntry, explain, failed, load, make, showList } from "./gedeeld.js";

const KEY = "lexscope-overzicht";
const LARGEST = 10_000; // Bytes. Een volledige keuze is veel kleiner.
const panel = document.getElementById("keuze");
const notice = document.getElementById("melding");
const count = document.getElementById("aantal");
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

/** Zonder opslag werkt de pagina ook, maar dan staat dat er. */
function keep(choice) {
  const text = JSON.stringify(choice);
  let kept = true;
  try {
    if (text === "{}") localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, text);
  } catch {
    kept = false;
  }
  document.getElementById("niet-bewaard").hidden = kept;
}

function stored() {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

let show = () => {}; // Tot de gegevens er zijn.

function update() {
  const choice = chosen();
  const picked = boxes.filter((box) => box.checked);
  keep(choice);
  document.getElementById("gekozen").replaceChildren(...picked.map((box) => make("li", {}, nameOf(box))));
  download.hidden = clear.hidden = !picked.length;
  explain(choice.sector, choice.herkomst);
  show(choice);
}

function select(wanted) {
  for (const box of boxes) box.checked = wanted.has(box);
  update();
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
  return (choice) => {
    for (const section of sections) section.hidden = true;
    if (!Object.keys(choice).length) {
      count.textContent = "Kies een sector, herkomst of type. Dan zie je hier wat daarbij hoort.";
      return;
    }
    const fits = (row) =>
      Object.entries(choice).every(([group, values]) =>
        [row[group] ?? "onbekend"].flat().some((value) => values.includes(value)),
      );
    const found = rows.filter(fits);
    count.textContent = found.length
      ? `${amount(found.length, "dossier past", "dossiers passen")} bij je keuze.`
      : "Geen dossiers bij deze keuze.";
    if (!found.length) return;

    const chosenDates = dates.filter(({ row }) => fits(row));
    const recent = chosenDates.filter(({ day, ahead }) => !ahead && day >= sinds).reverse();
    const coming = chosenDates.filter(({ ahead }) => ahead);
    const expected = coming.filter((item) => item.expected).length;
    const running = found.filter((row) => row.lijst.includes("actief"));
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
const before = stored();
const { known, unknown } = parse(before);
select(known);
document.getElementById("aanpassen").open = !known.size;
if (before !== null && !known.size) notice.textContent = "De bewaarde keuze was niet te lezen en is gewist.";
else notice.textContent = rest(unknown, "je bewaarde keuze").trim();

panel.addEventListener("change", async ({ target }) => {
  if (target.type === "checkbox") {
    notice.replaceChildren();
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
  notice.textContent = "Je keuze is gewist.";
  document.getElementById("keuze-kop").focus(); // De knop zelf verdwijnt.
});

try {
  const [rows, timeline] = await Promise.all([load(index), load(tijdlijn)]);
  show = overview(rows, datesOf(rows, timeline, vandaag));
  show(chosen());
} catch (error) {
  failed();
  throw error;
}
