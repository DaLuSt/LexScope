// Een statische pagina merkt niet dat de dagelijkse controle stilligt. De browser wel.
const HOURS = 48;
const notice = document.getElementById("stil");
notice.hidden = Date.now() - Date.parse(notice.dataset.laatste) <= HOURS * 3600 * 1000;
