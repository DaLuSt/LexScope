// Het thema volgt het systeem, tot de bezoeker zelf kiest.
(function () {
  "use strict";
  const root = document.documentElement;
  const system = matchMedia("(prefers-color-scheme: dark)");
  let choice = null;
  try {
    choice = localStorage.getItem("thema");
  } catch {
    // Zonder opslag geldt de keuze alleen voor deze pagina.
  }
  const dark = () => (choice ? choice === "donker" : system.matches);
  const apply = () => {
    root.dataset.theme = dark() ? "dark" : "light";
    const button = document.getElementById("thema");
    if (button) button.textContent = dark() ? button.dataset.licht : button.dataset.donker;
  };
  apply();
  system.addEventListener("change", apply);
  document.addEventListener("DOMContentLoaded", () => {
    const button = document.getElementById("thema");
    button.hidden = false;
    button.addEventListener("click", () => {
      choice = dark() ? "licht" : "donker";
      try {
        localStorage.setItem("thema", choice);
      } catch {
        // Zie hierboven.
      }
      apply();
    });
    apply();
    // De taalkeuze houdt de filters en de plek vast.
    const other = document.getElementById("taal");
    for (const event of ["pointerdown", "contextmenu", "click"]) {
      other?.addEventListener(event, () => {
        other.search = location.search;
        other.hash = location.hash;
      });
    }
  });
})();
