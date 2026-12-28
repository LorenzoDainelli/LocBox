import { CAMBIO, INSIEME, MOLLA, esceUnaCopia, muovi, sale, saleInFila, via } from "./moti.js";
import { movimentoAcceso } from "./comune.js";

const uno = (id) => document.getElementById(id);
const pannelli = uno("st-pannelli");
const elenco = uno("st-elenco");
const chi = (cosa) => cosa.querySelector("img")?.getAttribute("src").split("/")[3] || "";
let mostrata = "";
let quale = -1;
let posti = new Map();
let approvate = uno("st-approvate").textContent;

function laScia(vecchi, verso) {
    if (!movimentoAcceso() || !vecchi.length) return;
    const scia = document.createElement("div");
    scia.className = "st-pannelli st-scia";
    scia.append(...vecchi);
    pannelli.after(scia);
    via(scia, [{}, { opacity: 0, transform: `translateX(${-36 * verso}px)` }], 240, INSIEME);
}

new MutationObserver((cambi) => {
    const vecchi = cambi.flatMap((c) => [...c.removedNodes]).filter((c) => c.nodeType === 1 && !c.isConnected);
    const ora = chi(pannelli);
    const tutti = [...elenco.children].map(chi);
    const posto = tutti.indexOf(ora);
    if (ora !== mostrata) {
        const verso = quale < 0 ? 0 : Math.sign(posto - quale) || 1;
        if (verso) laScia(vecchi, verso);
        muovi(pannelli, [{ opacity: 0, transform: verso ? `translateX(${36 * verso}px)` : "translateY(14px)" }, {}], CAMBIO, 0, INSIEME);
        saleInFila(document.querySelectorAll("#st-nome, #st-quale"));
    } else {
        const prima = new Set(vecchi.map((c) => c.dataset.quale).filter(Boolean));
        pannelli.querySelectorAll(".st-pannello").forEach((pannello) => {
            if (!prima.has(pannello.dataset.quale)) muovi(pannello, [{ opacity: 0, transform: "translateX(28px)" }, {}], 560, 0, INSIEME);
        });
    }
    mostrata = ora;
    quale = posto;
}).observe(pannelli, { childList: true });

new MutationObserver((cambi) => {
    for (const cambio of cambi) {
        const pannello = cambio.target;
        const prima = /\bscelta\b/.test(cambio.oldValue || "");
        if (!pannello.matches(".st-pannello") || prima === pannello.classList.contains("scelta")) continue;
        muovi(pannello.querySelector(".st-cornice"), [{ scale: "1" }, { scale: ".72" }, { scale: "1" }], 380, 0, MOLLA, "none", { pseudoElement: "::before" });
    }
}).observe(pannelli, { subtree: true, attributeFilter: ["class"], attributeOldValue: true });

new MutationObserver((cambi) => {
    const prima = posti;
    posti = new Map();
    let nuove = 0;
    for (const mini of elenco.children) {
        if (mini.matches(".esce-una-copia")) continue;
        const chiave = chi(mini);
        posti.set(chiave, mini.offsetLeft);
        const era = prima.get(chiave);
        if (era === undefined) muovi(mini, [{ opacity: 0, transform: "translateY(16px) scale(.8)" }, {}], 380, Math.min(nuove++, 20) * 28, MOLLA);
        else if (Math.abs(era - mini.offsetLeft) > 1) muovi(mini, [{ translate: `${era - mini.offsetLeft}px 0` }, { translate: "0px" }], 320, 0, INSIEME, "none");
    }
    const andate = cambi.flatMap((c) => [...c.removedNodes]).filter((c) => c.nodeType === 1 && !c.isConnected && c.matches(".st-mini") && !posti.has(chi(c)));
    if (!movimentoAcceso() || andate.length > 12) return;
    const riquadro = elenco.getBoundingClientRect();
    for (const mini of andate) {
        const x = prima.get(chi(mini));
        if (x === undefined) continue;
        mini.style.cssText = `position:fixed;left:${riquadro.left + x - elenco.offsetLeft - elenco.scrollLeft}px;top:${riquadro.top + 8}px`;
        document.body.append(mini);
        via(mini, [{}, { opacity: 0, transform: "scale(.7)" }], 220);
    }
}).observe(elenco, { childList: true });

for (const id of ["st-carica", "st-guarda", "st-zip", "st-forma", "st-avvia", "st-ferma", "st-scarica"]) {
    const cosa = uno(id);
    let nascosta = cosa.hidden;
    new MutationObserver(() => {
        if (cosa.hidden === nascosta) return;
        nascosta = cosa.hidden;
        if (nascosta) return;
        if (id === "st-carica") saleInFila(cosa.children, 2);
        sale(cosa);
    }).observe(cosa, { attributeFilter: ["hidden"] });
}

for (const id of ["st-adesso", "st-caricamento"]) {
    const cosa = uno(id);
    let vuota = !cosa.textContent;
    new MutationObserver(() => {
        if (vuota && cosa.textContent) muovi(cosa, [{ opacity: 0, transform: "translateY(6px)" }, {}], 260);
        vuota = !cosa.textContent;
    }).observe(cosa, { childList: true });
}

new MutationObserver(() => {
    const ora = uno("st-approvate").textContent;
    if (ora === approvate) return;
    muovi(uno("st-approvate"), [{ scale: ".6" }, { scale: "1" }], 320, 0, MOLLA, "none");
    approvate = ora;
}).observe(uno("st-approvate"), { childList: true });

const altro = document.querySelector(".st-altro");
const menu = altro.querySelector(".st-menu");
altro.querySelector("summary").addEventListener("click", () => {
    if (altro.open) esceUnaCopia(menu, [{}, { opacity: 0, transform: "translateY(-6px) scale(.97)" }], 160);
});
altro.addEventListener("toggle", () => {
    if (altro.open) muovi(menu, [{ opacity: 0, transform: "translateY(-8px) scale(.97)", transformOrigin: "100% 0" }, { transformOrigin: "100% 0" }], 220);
});

const vuota = uno("st-carica");
saleInFila(document.querySelectorAll(".st-testa > *"));
if (!vuota.hidden) saleInFila(vuota.children, 2);

let piano = 0;
pannelli.addEventListener("dblclick", () => {
    if (!movimentoAcceso()) return;
    clearTimeout(piano);
    pannelli.classList.add("st-piano");
    piano = setTimeout(() => pannelli.classList.remove("st-piano"), 340);
}, true);
