// De keuze blijft in de browser. Daarom staat ze niet in een formulier, dat haar in een adres kan
// zetten, en haalt de pagina altijd dezelfde bestanden op, wat er ook gekozen is.
import {
  BUDGET, dateEntry, datesOf, dossierEntry, explain, failed, fill, load, make, number, plural, showList,
} from "./gedeeld.js";
import texts from "./teksten-mijn.js";

const KEY = "lexscope-overzicht";
// Bytes. Een volledige keuze is veel kleiner.
const LARGEST = 10_000;
const panel = document.getElementById("keuze");
const notice = document.getElementById("melding");
const warning = document.getElementById("niet-bewaard");
const count = document.getElementById("aantal");
const tip = document.getElementById("tip");
const adjust = document.getElementById("aanpassen");
const [download, clear] = panel.querySelectorAll("button");
const { index, tijdlijn, vandaag, sinds } = panel.dataset;
// Hoeveel oudere, afgeronde dossiers er zijn. Die tellen alleen mee in het totaal: ze hebben geen
// recente of komende datum en lopen niet meer.
const older = JSON.parse(panel.dataset.ouder ?? "[]");
const groups = new Map(
  [...panel.querySelectorAll("fieldset")].map((group) => [group.dataset.groep, [...group.querySelectorAll("input")]]),
);
const boxes = [...groups.values()].flat();
const nameOf = (box) => box.labels[0].textContent.trim();
/** Zinnen achter elkaar. Een lege telt niet mee. */
const join = (...sentences) => sentences.filter(Boolean).join(" ");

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

// Wat er staat, voor zover dit tabblad weet.
let saved = stored();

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
  if (saved === null) warning.textContent = texts.notKept;
  else if (wanted === null) warning.textContent = texts.notCleared;
  else warning.textContent = texts.oldKept;
  return warning.hidden;
}

// Tot de gegevens er zijn.
let show = () => {};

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
    ? join(texts.changedElsewhere, rest(unknown, texts.unknownKept))
    : texts.clearedElsewhere;
}

const rest = (unknown, forms) => (unknown ? plural(unknown, forms) : "");

async function restore(file) {
  if (file.size > LARGEST) return texts.fileTooBig;
  const { known, unknown } = parse(await file.text());
  if (!known.size) return texts.fileWithoutChoice;
  select(known);
  keep();
  return join(texts.fileUsed, rest(unknown, texts.unknownInFile));
}

/** Een lijst die leeg kan zijn: dan staat dat er in woorden. */
function fillList(id, items, size, render, text) {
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
      count.textContent = texts.choose;
      return;
    }
    const found = rows.filter((row) => fits(row, choice));
    const others = older.filter((row) => fits(row, choice)).reduce((sum, { aantal }) => sum + aantal, 0);
    const total = found.length + others;
    count.textContent = total ? plural(total, texts.matches) : texts.noMatches;
    if (!total) return;

    const chosenDates = dates.filter(({ row }) => fits(row, choice));
    const recent = chosenDates.filter(({ day, ahead }) => !ahead && day >= sinds).reverse();
    const coming = chosenDates.filter(({ ahead }) => ahead);
    const expected = coming.filter((item) => item.expected).length;
    const running = found.filter(active);
    const { dagen } = panel.dataset;
    const lately = recent.length ? plural(recent.length, texts.recent, { dagen }) : fill(texts.noRecent, { dagen });
    fillList("recent", recent, 10, dateEntry, lately);
    fillList("komend", coming, 10, dateEntry, coming.length
      ? plural(coming.length, expected ? texts.comingExpected : texts.coming, { verwacht: number(expected) })
      : texts.noComing);
    fillList("lopend", running, 10, (row) => dossierEntry(row, typeName(row.type)), running.length
      ? plural(running.length, texts.running)
      : texts.noRunning);
  };
}

panel.hidden = false;
const before = saved;
const { known, unknown } = parse(before);
select(known);
const kept = keep();
if (before !== null && !known.size) notice.textContent = kept ? texts.unreadableCleared : texts.unreadable;
else notice.textContent = rest(unknown, texts.unknownKept);

panel.addEventListener("change", async ({ target }) => {
  if (target.type === "checkbox") {
    notice.replaceChildren();
    keep();
    update();
  } else if (target.files.length) {
    const [file] = target.files;
    notice.textContent = await restore(file).catch(() => texts.fileUnreadable);
    // Anders kan hetzelfde bestand niet nog een keer.
    target.value = "";
  }
});
download.addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(chosen())], { type: "application/json" }));
  make("a", { href: url, download: "lexscope-mijn-overzicht.json" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
});
clear.addEventListener("click", () => {
  select(new Set());
  notice.textContent = keep() ? texts.cleared : texts.unchecked;
  // De knop zelf verdwijnt.
  document.getElementById("keuze-kop").focus();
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
