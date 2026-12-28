import { siStaScrivendo } from "./comune.js";

const CHIAVE = "officina.modifica.carta";
const mazzo = document.querySelector("[data-mo-mazzo]");
const carte = [...mazzo.querySelectorAll("[data-mo-carta]")];

function ricordata() {
    try { return sessionStorage.getItem(CHIAVE); } catch (errore) { return null; }
}

function scegli(id, ricorda = true) {
    const qui = carte.findIndex((carta) => carta.dataset.moCarta === String(id));
    if (qui < 0) return false;
    carte.forEach((carta, i) => {
        carta.style.setProperty("--a", Math.abs(i - qui));
        carta.style.setProperty("--s", Math.sign(i - qui));
        carta.classList.toggle("lontana", Math.abs(i - qui) > 4);
        carta.tabIndex = Math.abs(i - qui) > 3 ? -1 : 0;
        if (i === qui) carta.setAttribute("aria-current", "true");
        else carta.removeAttribute("aria-current");
    });
    mazzo.querySelectorAll("[data-mo-detto]").forEach((uno) => {
        uno.hidden = uno.dataset.moDetto !== String(id);
    });
    if (ricorda) try { sessionStorage.setItem(CHIAVE, id); } catch (errore) {  }
    return true;
}

carte.forEach((carta) => carta.addEventListener("click", () => {
    if (carta.hasAttribute("aria-current")) {
        mazzo.querySelector("[data-mo-detto]:not([hidden]) [data-mo-apri]")?.click();
    } else scegli(carta.dataset.moCarta);
}));

document.addEventListener("keydown", (evento) => {
    if (!["ArrowLeft", "ArrowRight"].includes(evento.key) || siStaScrivendo(evento.target)
        || evento.ctrlKey || evento.metaKey || evento.altKey) return;
    const qui = carte.findIndex((carta) => carta.hasAttribute("aria-current"));
    const altra = carte[qui + (evento.key === "ArrowRight" ? 1 : -1)];
    if (altra) { evento.preventDefault(); scegli(altra.dataset.moCarta); }
});

if (carte.length) {
    if (!scegli(ricordata(), false)) scegli(mazzo.dataset.parte, false);
    requestAnimationFrame(() => requestAnimationFrame(() => mazzo.classList.add("pronto")));
}
