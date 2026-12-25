import { dutchDate, entry, failed, filters, load, make, readUrl, showList, showUnknown, writeUrl } from "./gedeeld.js";

const form = document.getElementById("filters");
const chart = document.getElementById("grafiek");
const bars = document.getElementById("staven");
const heading = document.getElementById("periode");
const today = chart.dataset.vandaag;
const SLOT_LENGTH = { 0: 4, 4: 7, 7: 10 }; // Alle jaren toont jaren, een jaar maanden, een maand dagen.
const SHORT_MONTHS = "jan feb mrt apr mei jun jul aug sep okt nov dec".split(" ");
const number = (value) => value.toLocaleString("nl");
const dates = (value) => (value === 1 ? "1 datum" : `${number(value)} datums`);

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
  const label = `${dutchDate(slot)}: ${dates(total)}, Nederland ${number(nl)}, Europese Unie ${number(eu)}`;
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

try {
  const [index, timeline] = await Promise.all([load(form.dataset.index), load(form.dataset.tijdlijn)]);
  const byId = new Map(index.map((row) => [row.id, row]));
  const events = timeline.gebeurtenissen.map(([day, dossier, name, expected]) => ({
    day,
    row: byId.get(timeline.dossiers[dossier]),
    name: timeline.namen[name],
    expected: Boolean(expected),
    ahead: day > today || (day === today && Boolean(expected)),
  }));
  const known = [today, ...events.map(({ day }) => day)].sort();
  const first = Number(known[0].slice(0, 4));
  const last = Number(known.at(-1).slice(0, 4));
  const years = Array.from({ length: last - first + 1 }, (_, i) => String(first + i));
  form.elements.jaar.append(...years.toReversed().map((year) => make("option", {}, year)));

  let period = "";

  /** Zonder iets in de URL begint de pagina bij dit jaar. */
  const readState = () => {
    const unknown = readUrl(form);
    const wanted = new URLSearchParams(location.search).get("periode") ?? (location.search ? "" : today.slice(0, 4));
    const valid = /^\d{4}(-(0[1-9]|1[0-2]))?$/.test(wanted) && years.includes(wanted.slice(0, 4));
    period = valid ? wanted : "";
    form.elements.jaar.value = period.slice(0, 4);
    if (wanted && wanted !== "alles" && !valid) unknown.push(["Periode", wanted]);
    showUnknown(unknown);
  };

  const render = ({ day, row, name, expected, ahead }) => {
    const badge = ahead || expected
      ? [make("span", { class: expected ? "expected" : "fixed" }, expected ? "verwachte datum" : "vastgestelde datum")]
      : [];
    return entry(row, make("time", { datetime: day }, dutchDate(day)), name, ...badge);
  };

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

    heading.textContent = period ? dutchDate(period) : "Alle jaren";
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
    document.getElementById("aantal").textContent = chosen.length
      ? `${dates(chosen.length)}: ${number(past.length)} geweest, ${number(ahead.length)} nog te komen` +
        (expected ? `, waarvan ${number(expected)} verwacht` : "")
      : "Geen datums gevonden. Kies een andere periode of andere filters.";
    for (const [id, items, size] of [["toekomst", ahead, 10], ["verleden", past, 50]]) {
      const section = document.getElementById(id);
      section.hidden = !items.length;
      showList(section, items, size, render);
    }
  };

  const save = () => {
    showUnknown();
    const { jaar, ...values } = filters(form);
    writeUrl({ ...values, periode: period || "alles" }, { push: true });
  };
  function zoom(to) {
    period = to;
    form.elements.jaar.value = period.slice(0, 4);
    save();
    draw();
    heading.tabIndex = -1;
    heading.focus();
  }

  document.getElementById("uit").addEventListener("click", () => zoom(period.length === 7 ? period.slice(0, 4) : ""));
  form.addEventListener("change", (event) => {
    if (event.target.name === "jaar") period = event.target.value;
    save();
    draw();
  });
  form.addEventListener("reset", () =>
    setTimeout(() => {
      period = "";
      save();
      draw();
    }),
  );
  addEventListener("popstate", () => {
    readState();
    draw();
  });

  readState();
  form.hidden = false;
  chart.hidden = false;
  draw();
} catch (error) {
  failed();
  throw error;
}
