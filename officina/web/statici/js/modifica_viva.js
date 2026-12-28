import { INSIEME, MOLLA, muovi, posti, sale, saleInFila, scivola } from "./moti.js";

const tutti = (cosa) => [...document.querySelectorAll(cosa)];
const RICORDO = "modifica.visti";

function ricordo() {
    try { return JSON.parse(sessionStorage.getItem(RICORDO)) || {}; } catch (errore) { return {}; }
}

function ricorda(cose) {
    try { sessionStorage.setItem(RICORDO, JSON.stringify({ ...ricordo(), ...cose })); } catch (errore) { return; }
}

function ilMazzo() {
    const carte = tutti("[data-mo-carta]");
    const prima = ricordo().carte || {};
    const ora = Object.fromEntries(carte.map((carta) => [carta.dataset.moCarta, carta.querySelector(".mo-q")?.dataset.come]));
    saleInFila(tutti(".m1-t:not([hidden])"));
    carte.filter((carta) => !carta.classList.contains("lontana")).forEach((carta, k) => {
        muovi(carta, [{ opacity: 0, translate: "0 60px", scale: .7 }, { translate: "0 0", scale: 1 }], 520, k * 45);
        const come = ora[carta.dataset.moCarta];
        if (come === "pronto" && prima[carta.dataset.moCarta] && prima[carta.dataset.moCarta] !== come) {
            muovi(carta.querySelector(".mo-q"), [{ transform: "scale(1)" }, { transform: "scale(1.035)" }, { transform: "scale(1)" }], 560, 520);
        }
    });
    ricorda({ carte: ora });
    let era = tutti(".m1-t:not([hidden])")[0];
    new MutationObserver(() => {
        const adesso = tutti(".m1-t:not([hidden])")[0];
        if (adesso && adesso !== era) saleInFila(adesso.children);
        era = adesso;
    }).observe(document.querySelector(".m1-giu"), { subtree: true, attributeFilter: ["hidden"] });
}

function iFatti() {
    const tessere = tutti(".mo-te");
    const chiave = (tessera) => tessere.indexOf(tessera);
    const vedute = () => tessere.filter((tessera) => !tessera.hidden);
    const nomi = tessere.map((tessera) => tessera.querySelector(".mo-im").getAttribute("href"));
    const conosciuti = ricordo().fatti;
    tessere.forEach((tessera, k) => {
        if (conosciuti && !conosciuti.includes(nomi[k])) {
            tessera.scrollIntoView({ block: "nearest" });
            muovi(tessera, [{ opacity: 0, transform: "scale(.8)" }, {}], 420, 120, MOLLA);
        } else sale(tessera, Math.min(k, 14));
    });
    ricorda({ fatti: nomi });
    document.addEventListener("click", (evento) => {
        if (!evento.target.closest("[data-mo-filtro]")) return;
        const prima = posti(vedute(), chiave);
        requestAnimationFrame(() => {
            const ora = vedute();
            scivola(prima, ora, chiave, 360);
            ora.filter((tessera) => !prima.has(chiave(tessera))).forEach((tessera, k) => muovi(tessera, [{ opacity: 0, transform: "scale(.94)" }, {}], 320, Math.min(k, 14) * 28, INSIEME));
            saleInFila(tutti("[data-mo-vuoto]:not([hidden]) > *"));
        });
    }, true);
}

if (document.querySelector("[data-mo-carta]")) ilMazzo();
else if (document.querySelector(".mo-te")) iFatti();
saleInFila(tutti(".mo-vuoto:not([hidden]) > *"));
