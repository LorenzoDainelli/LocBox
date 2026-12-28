import { ESCE, INSIEME, MOLLA, copiaFerma, muovi, sale, saleInFila, via } from "./moti.js";

const uno = (cosa, dove = document) => dove.querySelector(cosa);
const tutti = (cosa, dove = document) => [...dove.querySelectorAll(cosa)];
const casa = uno(".et-pagina");
const mondo = document.getElementById("mondo");
const CASELLE = 160;
let arrivo = true;
let toccata = 0;

const lungo = (filo) => filo.getTotalLength();
function tracciaIlFilo(filo, durata, attesa = 0) {
    const L = lungo(filo);
    muovi(filo, [{ strokeDasharray: L, strokeDashoffset: L }, { strokeDasharray: L, strokeDashoffset: 0 }], durata, attesa);
}

function chiave(pillola) {
    const dati = pillola.dataset;
    const nodo = dati.pmio ?? dati.pia;
    if (nodo) return `nodo ${dati.di} ${nodo}`;
    if (dati.gente) return `gente ${dati.gente}`;
    if (dati.oggZona) return `oggetto ${dati.oggZona}`;
    return dati.nessuna ? "nessuna" : dati.nonso ? "nonso" : null;
}

const posto = (cosa) => [cosa.offsetLeft, cosa.offsetTop];
const batte = (cosa) => muovi(cosa, [{ transform: "scale(.94)" }, { transform: "scale(1.04)" }, {}], 260);

function vola(pillola) {
    const scena = document.getElementById("scena");
    if (!scena || !pillola.offsetWidth) return;
    const da = pillola.getBoundingClientRect();
    const a = scena.getBoundingClientRect();
    const copia = copiaFerma(pillola);
    via(copia, [{ opacity: .9 }, { opacity: .9, offset: .6 }, {
        opacity: 0,
        transform: `translate(${a.left + a.width / 2 - da.left - da.width / 2}px, ${a.top + a.height * .55 - da.top}px) scale(1.5)`,
    }], 620, INSIEME);
}

function lePillole(riga) {
    let prima = new Map();
    const ricorda = () => {
        prima = new Map(tutti(".et-pillola", riga).filter((una) => chiave(una) && una.offsetWidth)
            .map((una) => [chiave(una), [posto(una), una.classList.contains("et-mio")]]));
    };
    new MutationObserver(() => {
        const era = prima;
        const ora = tutti(".et-pillola", riga).filter((una) => una.offsetWidth);
        const mie = performance.now() - toccata < 900;
        ricorda();
        if (arrivo) return;
        ora.forEach((una, k) => {
            const vecchia = era.get(chiave(una));
            const mia = una.classList.contains("et-mio");
            if (!vecchia) sale(una, k);
            else {
                const [x, y] = posto(una);
                const [[vx, vy]] = vecchia;
                if (Math.abs(vx - x) + Math.abs(vy - y) > 1) muovi(una, [{ translate: `${vx - x}px ${vy - y}px` }, { translate: "0px" }], 280);
            }
            if (mie && mia !== Boolean(vecchia?.[1])) {
                batte(una);
                if (mia) vola(una);
            }
        });
    }).observe(riga, { childList: true });
    ricorda();
}

function lAlbero() {
    let parte = null;
    let miei = new Set();
    new MutationObserver(() => {
        const fili = tutti(".et-fili path", mondo);
        const adesso = uno("#schede [aria-selected='true']")?.dataset.parte;
        const ora = new Set(fili.filter((filo) => filo.classList.contains("et-mio")).map((filo) => filo.dataset.f));
        if (fili.length && adesso !== parte) {
            fili.slice(0, 400).forEach((filo, k) => tracciaIlFilo(filo, 560, 120 + Math.min(k, 40) * 9));
            tutti(".et-nodo", mondo).slice(0, 40).forEach((nodo, k) => muovi(nodo, [{ opacity: 0, translate: "0 12px" }, { translate: "0 0" }], 320, Math.min(k, 12) * 28));
            parte = adesso;
        } else if (!arrivo) {
            fili.filter((filo) => ora.has(filo.dataset.f) && !miei.has(filo.dataset.f)).forEach((filo) => tracciaIlFilo(filo, 420));
        }
        miei = ora;
    }).observe(mondo, { childList: true });
}

function iSegni() {
    const punti = [0, 1, 2].map((parte) => document.getElementById(`punto-r${parte}`));
    let fatti = punti.map((punto) => punto.classList.contains("fatto"));
    new MutationObserver(() => {
        const ora = punti.map((punto) => punto.classList.contains("fatto"));
        const nuovi = ora.map((si, k) => si && !fatti[k]);
        fatti = ora;
        if (arrivo || !nuovi.includes(true)) return;
        nuovi.forEach((si, k) => { if (si) muovi(uno("svg", punti[k].parentElement), [{ scale: .4 }, { scale: 1 }], 420, 0, MOLLA); });
        if (ora.every(Boolean)) muovi(document.getElementById("et-avanti"), [{ scale: 1 }, { scale: 1.03 }, { scale: 1 }], 420, 160);
    }).observe(document.getElementById("tre"), { subtree: true, attributeFilter: ["class"] });
}

document.addEventListener("click", () => { toccata = performance.now(); }, true);
document.addEventListener("keydown", () => { toccata = performance.now(); }, true);
document.addEventListener("etichetta-si-prepara", () => { arrivo = true; });
function arriva() {
    tutti(".et-parte .et-pillola, .et-parte .vuote", casa).filter((una) => una.offsetWidth).forEach((una, k) => sale(una, Math.min(k, 10) * .5));
    requestAnimationFrame(() => { arrivo = false; });
}
document.addEventListener("etichetta-arriva", arriva);
document.addEventListener("etichetta-limite", ({ detail }) => {
    muovi(document.getElementById("scorre"), [{ translate: "0px" }, { translate: `${detail * -18}px` }, { translate: "0px" }], 280);
});
tutti(".et-parte .et-pillole", casa).forEach(lePillole);
if (mondo) lAlbero();
iSegni();
if (document.getElementById("conta")?.textContent.trim().match(/^\d/)) arriva();
saleInFila(tutti(".et-testa, .et-scena, .en-cerca, .et-parte, .en-avanti, .et-tela", casa).filter((cosa) => cosa.offsetWidth));

function leCaselle(striscia) {
    let prima = null;
    new MutationObserver(() => {
        const celle = [...striscia.children];
        const ora = celle.map((cella) => cella.className.replace(/ qui\b/, ""));
        const era = prima;
        prima = ora;
        const inizio = Math.max(0, celle.findIndex((cella) => cella.classList.contains("qui")) - CASELLE / 2);
        celle.slice(inizio, inizio + CASELLE).forEach((cella, k) => {
            if (era && era[inizio + k] === ora[inizio + k]) return;
            muovi(cella, [{ transform: "scaleY(.2)" }, {}], 300, era ? 0 : k * 9, MOLLA);
        });
    }).observe(striscia, { childList: true });
}

function laSagoma(velo) {
    muovi(velo, [{ opacity: 0 }, {}], 180);
    saleInFila(tutti(".sn-capo, .sg-video, .sn-attrezzi > *, .sn-barra > .sg-fila, .sg-lato > *", velo).filter((cosa) => cosa.offsetWidth), .7);
    tutti(".sg-striscia", velo).forEach(leCaselle);
}

document.addEventListener("sagoma-toccata", ({ target, detail: { x, y } }) => {
    const giro = document.createElement("i");
    giro.className = "sg-onda";
    giro.style.cssText = `left:${x * 100}%;top:${y * 100}%`;
    target.parentElement.append(giro);
    via(giro, [{ opacity: 1, scale: .1 }, { opacity: 0, scale: 1.5 }], 520);
});
document.addEventListener("sagoma-trovata", ({ target, detail: { x, y } }) => {
    const centro = `at ${x * 100}% ${y * 100}%`;
    target.style.maskImage = `radial-gradient(circle farthest-corner ${centro}, #000 var(--sg-apre), transparent calc(var(--sg-apre) + .5%))`;
    const apre = muovi(target, [{ "--sg-apre": "0%" }, { "--sg-apre": "100%" }], 520, 0, ESCE);
    const libera = () => { target.style.maskImage = ""; };
    if (apre) apre.finished.then(libera, libera);
    else libera();
});
document.addEventListener("sagoma-salvata", ({ target }) => {
    muovi(target, [{ opacity: .15 }, { opacity: 1 }], 420);
    muovi(document.getElementById("sg-salva"), [{ scale: .94 }, { scale: 1 }], 360, 0, MOLLA);
});
new MutationObserver((cambi) => cambi.forEach((cambio) => cambio.addedNodes.forEach((nato) => {
    if (nato.nodeType === 1 && nato.classList.contains("sg-velo")) laSagoma(nato);
}))).observe(document.body, { childList: true });
