// Gedeeld door de pagina's Dossiers en Tijdlijn. Tekst uit de gegevens gaat altijd via
// textContent, nooit als HTML.

const MONTHS = "januari februari maart april mei juni juli augustus september oktober november december".split(" ");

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

/** Toon een lange lijst in stukken. */
export function showList(section, items, size, render) {
  const list = section.querySelector("ol");
  const more = section.querySelector("button");
  let shown = 0;
  const next = () => {
    const first = shown;
    list.append(...items.slice(shown, shown + size).map(render));
    shown += size;
    more.hidden = shown >= items.length;
    return list.children[first];
  };
  list.replaceChildren();
  next();
  more.onclick = () => next().querySelector("a").focus();
}

export async function load(name) {
  const response = await fetch(name);
  if (!response.ok) throw new Error(`${name}: ${response.status}`);
  return response.json();
}

export function failed() {
  document
    .getElementById("aantal")
    .replaceChildren(
      "De gegevens konden niet worden geladen. Laad de pagina opnieuw of bekijk ",
      make("a", { href: "alle-dossiers.html" }, "alle dossiers"),
      ".",
    );
}

/** Zet de filters uit de URL in het formulier. Onbekende waarden vallen weg. */
export function readUrl(form) {
  const wanted = new URLSearchParams(location.search);
  for (const field of form.elements) {
    if (!field.name) continue;
    field.value = wanted.get(field.name) ?? "";
    if (field.selectedIndex === -1) field.value = "";
  }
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
