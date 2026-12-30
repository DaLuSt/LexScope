import { offer } from "./exporteer.js";
import {
  BUDGET, certainty, dossierEntry, dutchDate, explain, failed, filters, fold, hasFailed, load, make, mentionOlder, once, plural, readUrl,
  showList, showUnknown, waiter, writeUrl,
} from "./gedeeld.js";
import texts from "./teksten-dossiers.js";

const form = document.getElementById("filters");
const budgets = document.getElementById("begrotingen");
const count = document.getElementById("aantal");
const results = document.getElementById("resultaten");

const compare = (a, b) => (a < b ? -1 : Number(a > b));

const plain = (text) =>
  text.replace(/[‘’ʼ´\x60]/g, "'").normalize("NFKD").toLowerCase().replace(/\p{M}/gu, "").replace(/\p{Pd}/gu, "-");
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
  // vergaderjaar ervoor en het stuknummer erna tellen niet mee. Voor de R van een rijkswet staat iets:
  // "36777 (R2211)". Zonder dat is het een CELEX-nummer, zoals "32026R1380".
  const paper = text.match(/^(?:\d{4}[/-]\d{2,4}\W+)?(\d{2}[ .]?\d{3}(?:[ -]?(?!nr\b)[a-z]{1,5}\b)?)(?:\W+r\d{4}\)?)?(?:,?\s*nr\b\W*\w+|-\d+)?\W*$/);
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

function matches(row, { q, lijst, sector, ouder, volgorde, ...exact }) {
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
  const text = number ? plural(number, others ? texts.budgetsToo : texts.budgetsOnly) : "";
  // Verandert er niets, dan blijft de melding staan. Anders leest een schermlezer haar opnieuw voor.
  if ((budgets.querySelector("span")?.textContent ?? "") === text) return;
  const button = make("button", { type: "button" }, texts.showBudgets);
  button.addEventListener("click", choose);
  budgets.replaceChildren(...(text ? [make("p", { class: "notice" }, make("span", {}, text), " ", button)] : []));
}

/** Alle woorden van een titel. Is er een vervolg, dan eindigt de lijsttitel op " …". */
const complete = (listed, rest, opening = "") => `${rest ? listed.slice(0, -2) + rest : listed} ${opening}`;

/** Een index en de zoektekst die erbij hoort. `sources` zijn adres en inhoud, voor de download. */
function part(index, zoektekst, readIndex) {
  const own = {};
  own.index = readIndex(async (options) => {
    const content = await load(index, "text", options);
    own.rows = JSON.parse(content);
    for (const row of own.rows) row.jaar = row.eerst.slice(0, 4);
    own.sources = [[index, content]];
  });
  own.text = once(async (options) => {
    const [content] = await Promise.all([load(zoektekst, "text", options), own.index()]);
    const byId = JSON.parse(content);
    for (const row of own.rows) {
      // Ontbreekt een dossier, dan is dit een fout: liever geen lijst dan een onvolledige.
      const [numbers, titles] = byId[row.id];
      const whole = titles.map((title) => (Array.isArray(title) ? complete(row.titel, ...title) : title));
      row.codes = numbers.map(compact);
      row.text = plain([row.titel, ...whole, ...numbers].join(" "));
    }
    own.searchable = [[zoektekst, content]];
  });
  return own;
}

try {
  const { index, zoektekst, ouderIndex, ouderZoektekst } = form.dataset;
  // De index is altijd nodig: lukt die niet, dan werkt de pagina niet.
  const current = part(index, zoektekst, (read) => {
    const request = read();
    return () => request;
  });
  const older = part(ouderIndex, ouderZoektekst, once);
  const partsFor = ({ ouder }) => (ouder ? [current, older] : [current]);
  /** Haal op wat er voor deze keuze nog ontbreekt. */
  const prepare = (wanted) => {
    const missing = partsFor(wanted).filter((own) => !(wanted.q ? own.searchable : own.rows));
    return missing.length ? Promise.all(missing.map((own) => (wanted.q ? own.text() : own.index()))) : null;
  };
  // Tegelijk met de index. Een fout blijkt bij het tonen.
  readUrl(form);
  prepare(filters(form))?.catch(() => {});
  await current.index();

  const countChosen = fold(form);
  // Bij lang wachten verdwijnt alles wat bij de vorige lijst hoort.
  const ready = waiter(results, count.parentElement, () => {
    explain();
    count.replaceChildren();
    document.getElementById("zonder-datum").hidden = true;
    offer([], "");
    mention(0);
    showList(results, [], 50, dossierEntry);
  });
  /** Met `state` ziet wie terugkomt van een dossier evenveel rijen op dezelfde plek. */
  const show = async (state) => {
    const wanted = filters(form);
    countChosen();
    mentionOlder(form.elements);
    const now = ready(prepare(wanted));
    if (now !== true && !(await now)) return;
    const parts = partsFor(wanted);
    const rows = parts.flatMap((own) => own.rows);
    // Een keuze heet naar het veld waarop de lijst staat, van oud naar nieuw. Zonder keuze staat de
    // nieuwste bovenaan. Wat geen datum heeft, staat altijd achteraan.
    const key = wanted.volgorde ?? "laatst";
    const way = wanted.volgorde ? 1 : -1;
    rows.sort((a, b) => !a[key] - !b[key] || way * (compare(a[key], b[key]) || compare(a.id, b.id)));
    const found = rows.filter((row) => matches(row, wanted));
    document.getElementById("zonder-datum").hidden = !wanted.volgorde || found.every((row) => row[key]);
    explain([wanted.sector], wanted.herkomst && [wanted.herkomst], wanted.type);
    if (wanted.q) {
      // Wie "stb-2026-3" zoekt, ziet die eerst en stb-2026-30 daarna.
      const number = wantedNumber(wanted.q);
      const exact = (row) => Number(row.codes.includes(number));
      found.sort((a, b) => exact(b) - exact(a));
    }
    const total = plural(found.length, texts.dossiers);
    count.textContent = found.length ? total : texts.noDossiers;
    offer(found, total, parts.flatMap((own) => (wanted.q ? [...own.sources, ...own.searchable] : own.sources)));
    const hidden = wanted.q && !wanted.type ? rows.filter((row) => matches(row, { ...wanted, type: BUDGET })) : [];
    mention(hidden.length, found.length, () => {
      form.elements.type.value = BUDGET;
      update(true);
      results.querySelector("li a").focus();
    });
    // "Eerste datum, oudste eerst" begint met de naam van de datum.
    const [name] = form.elements.volgorde.selectedOptions[0].text.split(",");
    const render = (row) => {
      const type = form.querySelector(`#type [value="${row.type}"]`).text;
      if (key === "laatst" || !row[key]) return dossierEntry(row, type);
      const badges = key === "volgend" ? [certainty(row.verwacht)] : [];
      return dossierEntry(row, type, `${name}: ${dutchDate(row[key])}`, ...badges);
    };
    showList(results, found, 50, render, state?.rows);
    if (state) scrollTo(0, state.top);
  };
  const restore = () => {
    showUnknown(readUrl(form));
    return show(history.state);
  };
  const update = (push) => {
    writeUrl(filters(form), { push });
    showUnknown();
    show();
  };

  results.addEventListener("click", (event) => {
    // Tijdens het laden hoort de lijst niet bij het adres.
    if (!event.target.closest("a") || results.hasAttribute("aria-busy")) return;
    history.replaceState({ rows: results.querySelectorAll("li").length, top: scrollY }, "");
  });
  let wait;
  form.elements.q.addEventListener("input", ({ target }) => {
    // Na een fout pas als het typen even stopt, niet bij elke toets.
    if (target.value.trim() && !hasFailed()) prepare(filters(form))?.catch(() => {});
    clearTimeout(wait);
    wait = setTimeout(update, 150);
  });
  form.addEventListener("change", (event) => event.target.name !== "q" && update(true));
  // Staat buiten het formulier.
  form.elements.ouder?.addEventListener("change", () => update(true));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    update();
  });
  form.addEventListener("reset", () => setTimeout(() => update(true)));
  addEventListener("popstate", restore);
  form.hidden = false;
  await restore();
} catch (error) {
  failed();
  throw error;
}
