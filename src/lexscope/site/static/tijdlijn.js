import {
  dateEntry, datesOf, dutchDate, failed, fill, filters, fold, load, make, mentionOlder, number, once, plural, readUrl,
  showList, showUnknown, waiter, writeUrl,
} from "./gedeeld.js";
import texts from "./teksten-tijdlijn.js";

const form = document.getElementById("filters");
const chart = document.getElementById("grafiek");
const bars = document.getElementById("staven");
const heading = document.getElementById("periode");
const today = chart.dataset.vandaag;
// Alle jaren toont jaren, een jaar maanden, een maand dagen.
const SLOT_LENGTH = { 0: 4, 4: 7, 7: 10 };
const SHORT_MONTHS = texts.shortMonths.split(" ");
const dates = (value) => plural(value, texts.dates);

/** De staven binnen een periode: jaren, maanden of dagen. */
function slots(period, years) {
  if (!period) return years;
  const [year, month] = period.split("-").map(Number);
  const size = month ? new Date(Date.UTC(year, month, 0)).getUTCDate() : 12;
  return Array.from({ length: size }, (_, i) => `${period}-${String(i + 1).padStart(2, "0")}`);
}

function shortName(slot) {
  if (slot.length === 10) return String(Number(slot.slice(8)));
  return slot.length === 7 ? SHORT_MONTHS[Number(slot.slice(5)) - 1] : slot;
}

/** Eén staaf. Jaren en maanden zijn knoppen om in te zoomen, dagen niet. */
function drawBar(slot, { nl, eu }, highest, zoom) {
  const total = nl + eu;
  const label = fill(texts.bar, { periode: dutchDate(slot), datums: dates(total), nl: number(nl), eu: number(eu) });
  const stack = make("span", { class: "stack", "aria-hidden": "true" });
  for (const [origin, count] of [["eu", eu], ["nl", nl]]) {
    if (!count) continue;
    const part = make("span", { class: `part ${origin}` });
    part.style.height = `${(100 * count) / highest}%`;
    stack.append(part);
  }
  const day = slot.length === 10;
  const bar = make(
    day ? "span" : "button",
    { title: label },
    make("span", { class: "visually-hidden" }, label),
    stack,
    make("span", { class: "tick", "aria-hidden": "true" }, shortName(slot)),
  );
  if (!day) {
    if (total) stack.prepend(make("span", { class: "total" }, number(total)));
    bar.type = "button";
    bar.disabled = !total;
    bar.addEventListener("click", () => zoom(slot));
  }
  if (today.startsWith(slot)) bar.classList.add("today");
  return bar;
}

const datesFrom = async (index, timeline, options) =>
  datesOf(...(await Promise.all([load(index, "json", options), load(timeline, "json", options)])), today);

try {
  const { index, tijdlijn, ouderIndex, ouderTijdlijn } = form.dataset;
  let older;
  const loadOlder = once(async (options) => {
    older = await datesFrom(ouderIndex, ouderTijdlijn, options);
  });
  const prepare = () => (form.elements.ouder?.checked && !older ? loadOlder() : null);
  // Tegelijk met de andere datums. Een fout blijkt bij het tonen.
  readUrl(form);
  prepare()?.catch(() => {});
  const current = await datesFrom(index, tijdlijn);
  let events = [];
  let years = [];
  let period = "";

  /** Kies de datums, met de jaren die daarbij horen. */
  const collect = () => {
    const all = form.elements.ouder?.checked ? [...current, ...older] : current;
    if (all.length === events.length) return;
    events = all.sort((a, b) => (a.day < b.day ? -1 : Number(a.day > b.day)));
    const first = Math.min(today.slice(0, 4), events[0]?.day.slice(0, 4) ?? Infinity);
    const last = Math.max(today.slice(0, 4), events[events.length - 1]?.day.slice(0, 4) ?? 0);
    years = Array.from({ length: last - first + 1 }, (_, i) => String(first + i));
    const { jaar } = form.elements;
    jaar.replaceChildren(jaar.options[0], ...[...years].reverse().map((year) => make("option", {}, year)));
  };

  const countChosen = fold(form);
  const draw = () => {
    const { herkomst, type, fase } = filters(form);
    const chosen = events.filter(
      ({ day, row }) =>
        day.startsWith(period) &&
        (!herkomst || row.herkomst === herkomst) &&
        (!type || row.type === type) &&
        (!fase || row.fase === fase),
    );
    const counts = new Map(slots(period, years).map((slot) => [slot, { nl: 0, eu: 0 }]));
    for (const { day, row } of chosen) counts.get(day.slice(0, SLOT_LENGTH[period.length]))[row.herkomst] += 1;
    const highest = Math.max(1, ...[...counts.values()].map(({ nl, eu }) => nl + eu));

    form.elements.jaar.value = period.slice(0, 4);
    countChosen();
    chart.hidden = false;
    heading.textContent = period ? dutchDate(period) : texts.allYears;
    document.getElementById("uit").hidden = !period;
    document.getElementById("uitleg").hidden = period.length === 7;
    bars.replaceChildren(...[...counts].map(([slot, count]) => drawBar(slot, count, highest, zoom)));
    bars.dataset.per = { 0: "jaar", 4: "maand", 7: "dag" }[period.length];
    // Schuif bij veel jaren naar vandaag, zonder de pagina zelf te verschuiven.
    const now = bars.querySelector(".today");
    bars.scrollLeft = now ? now.offsetLeft - bars.offsetLeft - bars.clientWidth / 2 : 0;

    const ahead = chosen.filter((event) => event.ahead);
    const past = chosen.filter((event) => !event.ahead).reverse();
    const expected = ahead.filter((event) => event.expected).length;
    const counted = {
      datums: dates(chosen.length),
      geweest: number(past.length),
      komend: number(ahead.length),
      verwacht: number(expected),
    };
    document.getElementById("aantal").textContent = chosen.length
      ? fill(expected ? texts.summaryExpected : texts.summary, counted)
      : texts.noDates;
    for (const [id, items, size] of [["toekomst", ahead, 10], ["verleden", past, 50]]) {
      const section = document.getElementById(id);
      section.hidden = !items.length;
      showList(section, items, size, dateEntry);
    }
  };

  const count = document.getElementById("aantal");
  const ready = waiter(chart, count, () => {
    count.replaceChildren();
    bars.replaceChildren();
    for (const id of ["toekomst", "verleden"]) document.getElementById(id).hidden = true;
  });
  /** Uit de URL komen `unknown`, de waarden die niet bestaan, en `wanted`, de periode die er staat. */
  const show = async (unknown, wanted) => {
    mentionOlder(form.elements);
    const now = ready(prepare());
    if (now !== true && !(await now)) return;
    collect();
    if (!years.includes(period.slice(0, 4))) period = "";
    if (wanted && wanted !== "alles" && wanted !== period) unknown.push([texts.period, wanted]);
    if (unknown) showUnknown(unknown);
    draw();
  };
  /** Zonder iets in de URL begint de pagina bij dit jaar. */
  const restore = () => {
    const unknown = readUrl(form);
    const wanted = new URLSearchParams(location.search).get("periode") ?? (location.search ? "" : today.slice(0, 4));
    period = /^\d{4}(-(0[1-9]|1[0-2]))?$/.test(wanted) ? wanted : "";
    return show(unknown, wanted);
  };
  const update = () => {
    showUnknown();
    const { jaar, ...values } = filters(form);
    writeUrl({ ...values, periode: period || "alles" }, { push: true });
    show();
  };
  function zoom(to) {
    period = to;
    update();
    heading.tabIndex = -1;
    heading.focus();
  }

  document.getElementById("uit").addEventListener("click", () => zoom(period.length === 7 ? period.slice(0, 4) : ""));
  form.addEventListener("change", (event) => {
    if (event.target.name === "jaar") period = event.target.value;
    update();
  });
  // Staat buiten het formulier. Zonder oudere dossiers kan de gekozen periode vervallen.
  form.elements.ouder?.addEventListener("change", ({ target }) => {
    if (!target.checked) collect();
    if (!years.includes(period.slice(0, 4))) period = "";
    update();
  });
  form.addEventListener("reset", () =>
    setTimeout(() => {
      period = "";
      update();
    }),
  );
  addEventListener("popstate", restore);

  form.hidden = false;
  await restore();
} catch (error) {
  failed();
  throw error;
}
