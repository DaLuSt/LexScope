import { offer } from "./exporteer.js";
import {
  BUDGET, dossierEntry, explain, failed, filters, load, make, plural, readUrl, showList, showUnknown, writeUrl,
} from "./gedeeld.js";
import texts from "./teksten-dossiers.js";

const form = document.getElementById("filters");
const budgets = document.getElementById("begrotingen");
const count = document.getElementById("aantal");
const results = document.getElementById("resultaten");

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
  const text = number ? plural(number, others ? texts.budgetsToo : texts.budgetsOnly) : "";
  // Verandert er niets, dan blijft de melding staan. Anders leest een schermlezer haar opnieuw voor.
  if ((budgets.querySelector("span")?.textContent ?? "") === text) return;
  const button = make("button", { type: "button" }, texts.showBudgets);
  button.addEventListener("click", choose);
  budgets.replaceChildren(...(text ? [make("p", { class: "notice" }, make("span", {}, text), " ", button)] : []));
}

try {
  const { index, zoektekst } = form.dataset;
  const indexed = load(index, "text").then((content) => ({ content, rows: JSON.parse(content) }));
  let text, request, cache;
  /** Haal op waarin iemand zoekt. Na een storing mag dat opnieuw, maar dan niet uit de cache. */
  const prepare = () =>
    (request ??= Promise.all([load(zoektekst, "text", { cache, signal: AbortSignal.timeout?.(30_000) }), indexed])
      .then(([content, { rows }]) => {
        const byId = JSON.parse(content);
        for (const row of rows) {
          // Ontbreekt een dossier, dan is dit een fout: liever geen lijst dan een onvolledige.
          const [numbers, titles] = byId[row.id];
          // Een titel in een lijst is het vervolg op de lijsttitel, zonder " …".
          const whole = titles.map((title) => (Array.isArray(title) ? row.titel.slice(0, -2) + title[0] : title));
          row.codes = numbers.map(compact);
          row.text = plain([row.titel, ...whole, ...numbers].join(" "));
        }
        text = content;
      })
      .catch((error) => {
        request = null;
        cache = "reload";
        throw error;
      }));
  // Tegelijk met de index. Een fout blijkt bij het tonen.
  if (new URLSearchParams(location.search).get("q")?.trim()) prepare().catch(() => {});
  const { content, rows } = await indexed;

  /** Haal alles weg wat bij de vorige lijst hoort. */
  const clear = () => {
    explain();
    count.replaceChildren();
    offer([], "");
    mention(0);
    showList(results, [], 50, dossierEntry);
  };
  let turn = 0;
  let slow;
  const settle = () => {
    clearTimeout(slow);
    slow = null;
    results.removeAttribute("aria-busy");
  };
  /** Met `state` ziet wie terugkomt van een dossier evenveel rijen op dezelfde plek. */
  const show = async (state) => {
    const mine = ++turn;
    const wanted = filters(form);
    if (wanted.q && !text) {
      results.setAttribute("aria-busy", "true");
      // Even blijft de vorige lijst staan, zodat er op een gewone verbinding niets flikkert.
      slow ??= setTimeout(clear, 300);
      const error = await prepare().catch((reason) => reason);
      if (mine !== turn) return;
      if (error) {
        console.error(error);
        clear();
        failed();
        return settle();
      }
    }
    const found = rows.filter((row) => matches(row, wanted));
    explain([wanted.sector], wanted.herkomst && [wanted.herkomst], wanted.type);
    if (wanted.q) {
      // Wie "stb-2026-3" zoekt, ziet die eerst en stb-2026-30 daarna.
      const number = wantedNumber(wanted.q);
      const exact = (row) => Number(row.codes.includes(number));
      found.sort((a, b) => exact(b) - exact(a));
    }
    const total = plural(found.length, texts.dossiers);
    count.textContent = found.length ? total : texts.noDossiers;
    offer(found, total, [[index, content], ...(wanted.q ? [[zoektekst, text]] : [])]);
    const hidden = wanted.q && !wanted.type ? rows.filter((row) => matches(row, { ...wanted, type: BUDGET })) : [];
    mention(hidden.length, found.length, () => {
      form.elements.type.value = BUDGET;
      update(true);
      results.querySelector("li a").focus();
    });
    const render = (row) => dossierEntry(row, form.querySelector(`#type [value="${row.type}"]`).text);
    showList(results, found, 50, render, state?.rows);
    settle();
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
    if (target.value.trim() && !cache) prepare().catch(() => {});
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
  form.hidden = false;
  await restore();
} catch (error) {
  failed();
  throw error;
}
