import { movimentoAcceso } from "./comune.js";

const RIGHE = [
    [".tg-trasporto", ":scope > button", false], [".tg-barra", ":scope > .tg-b", false],
    [".tg-coperte-tasti", ":scope > button", false], [".tg-mini", ":scope > button", true],
    [".rtv-genere", ":scope > button", true], [".rt-modi", ":scope > button", true], [".rt-rapporti", ":scope > button", true],
    [".rt-barra", ":scope > button:not(.principale)", false],
    [".rt-scelte", ":scope > *", false], [".rtv-comandi", ":scope > button", false], [".bn-seg", ":scope > button", true],
];
const QUALI = RIGHE.map(([riga]) => riga).join(", ");
const LONTANO = 26;
const stati = new Map();
let sopra = null;

const regola = (riga) => RIGHE.find(([quale]) => riga.matches(quale));
const tasti = (riga) => [...riga.querySelectorAll(regola(riga)[1])].filter((tasto) => tasto.offsetWidth);
const posto = (tasto) => [tasto.offsetLeft, tasto.offsetWidth, tasto.offsetTop, tasto.offsetHeight];

function casa(riga) {
    const acceso = regola(riga)[2] && tasti(riga).find((tasto) => tasto.getAttribute("aria-pressed") === "true");
    return acceso ? posto(acceso) : null;
}

function verso(riga, x) {
    const posti = tasti(riga).filter((tasto) => !tasto.disabled).map(posto);
    const dopo = posti.findIndex(([sinistra, largo]) => sinistra + largo / 2 > x);
    if (!posti.length) return null;
    const [a, b] = dopo < 0 ? [posti.at(-1), posti.at(-1)] : [posti[Math.max(0, dopo - 1)], posti[dopo]];
    if (b[0] - a[0] - a[1] > LONTANO) {
        const vicino = [a, b].find(([sinistra, largo]) => x >= sinistra - 6 && x <= sinistra + largo + 6);
        return vicino || null;
    }
    if (a === b) return x < a[0] - 6 || x > a[0] + a[1] + 6 ? null : a;
    const meta = [a, b].map(([sinistra, largo]) => sinistra + largo / 2);
    const quanto = Math.max(0, Math.min(1, ((x - meta[0]) / (meta[1] - meta[0]) - .5) * 1.8 + .5));
    const morbido = quanto * quanto * (3 - 2 * quanto);
    return a.map((valore, k) => valore + (b[k] - valore) * morbido);
}

function di(riga) {
    if (!stati.has(riga)) {
        const pillola = document.createElement("i");
        pillola.className = "st-pillola";
        pillola.setAttribute("aria-hidden", "true");
        stati.set(riga, { riga, pillola, x: null, ora: null, passo: 0, prima: 0 });
        riga.classList.add("st-riga");
    }
    const stato = stati.get(riga);
    if (stato.pillola.parentNode !== riga) riga.prepend(stato.pillola);
    return stato;
}

function scrivi(stato, valori) {
    stato.ora = valori;
    const [sinistra, largo, alto, altezza] = valori;
    stato.pillola.style.cssText = `width:${largo}px;height:${altezza}px;transform:translate(${sinistra}px, ${alto}px)`;
}

function muovi(riga, x) {
    const stato = di(riga);
    stato.x = x;
    const meta = x === null ? casa(riga) : verso(riga, x) || casa(riga);
    const viva = stato.pillola.classList.contains("c");
    stato.pillola.classList.toggle("c", Boolean(meta));
    if (!meta) return;
    if (!stato.ora || !viva || !movimentoAcceso()) {
        scrivi(stato, meta);
        return;
    }
    if (stato.passo) return;
    stato.prima = performance.now();
    const passo = (quando) => {
        stato.passo = 0;
        const arrivo = riga.isConnected && (stato.x === null ? casa(riga) : verso(riga, stato.x) || casa(riga));
        if (!arrivo) return;
        const quota = 1 - Math.exp(-Math.min(50, Math.max(0, quando - stato.prima)) / (stato.x === null ? 90 : 45));
        stato.prima = quando;
        const nuovi = stato.ora.map((valore, k) => valore + (arrivo[k] - valore) * quota);
        const fine = nuovi.reduce((somma, valore, k) => somma + Math.abs(valore - arrivo[k]), 0) < .3;
        scrivi(stato, fine ? arrivo : nuovi);
        if (!fine) stato.passo = requestAnimationFrame(passo);
    };
    stato.passo = requestAnimationFrame(passo);
}

function lascia() {
    const riga = sopra;
    sopra = null;
    if (riga?.isConnected) muovi(riga, null);
}

document.addEventListener("pointermove", (evento) => {
    if (evento.pointerType !== "mouse") return;
    const riga = evento.target.closest?.(QUALI) || null;
    if (riga !== sopra) lascia();
    if (!riga || evento.buttons) return;
    sopra = riga;
    muovi(riga, evento.clientX - riga.getBoundingClientRect().left - riga.clientLeft + riga.scrollLeft);
});
document.documentElement.addEventListener("pointerleave", lascia);

let atteso = 0;
function sistema() {
    atteso = 0;
    stati.forEach((stato, riga) => { if (!riga.isConnected) stati.delete(riga); });
    document.querySelectorAll(QUALI).forEach((riga) => {
        if (riga.offsetWidth && (stati.has(riga) || casa(riga))) muovi(riga, riga === sopra ? di(riga).x : null);
    });
}
const guarda = new MutationObserver((cambi) => {
    if (atteso) return;
    const conta = cambi.some((cambio) => (cambio.type === "attributes" ? cambio.target.closest(QUALI)
        : [...cambio.addedNodes].some((nato) => nato.nodeType === 1 && !nato.classList.contains("st-pillola") && (nato.matches(QUALI) || nato.closest(QUALI) || nato.querySelector(QUALI)))));
    if (conta) atteso = requestAnimationFrame(sistema);
});
document.querySelectorAll(".tg-pagina, dialog.ritocca, .bn-modi").forEach((zona) => {
    guarda.observe(zona, { subtree: true, childList: true, attributes: true, attributeFilter: ["aria-pressed", "hidden", "open"] });
});
sistema();
