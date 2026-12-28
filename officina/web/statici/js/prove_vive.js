import { MOLLA, muovi, rolla, sale } from "./moti.js";

const tutti = (cosa) => [...document.querySelectorAll(cosa)];
const numeri = () => tutti("#bn-voto, #bn-numeri dd");
const QUANTI = /^([\d.]+)( di [\d.]+)$/;

export const leggiINumeri = () => numeri().map((numero) => numero.textContent);

function conta(numero, prima, durata) {
    const nuovo = numero.textContent.match(QUANTI);
    if (!nuovo) {
        rolla(numero, prima, durata);
        return;
    }
    const quanto = document.createElement("span");
    quanto.textContent = nuovo[1];
    numero.replaceChildren(quanto, nuovo[2]);
    rolla(quanto, prima === null ? null : (prima.match(QUANTI) || [])[1] ?? null, durata);
}

export function lasciaIlPosto(come, prima) {
    if (come === "entra") tutti(".bn-voce, .bn-mezzo > *, .bn-seg, .bn-modo").forEach((cosa, k) => sale(cosa, Math.min(k, 14)));
    else if (come === "altro") tutti(".bn-mezzo > *").forEach((cosa, k) => sale(cosa, Math.min(k, 4)));
    if (come !== "stesso") {
        numeri().forEach((numero) => conta(numero, null, 760));
        muovi(document.getElementById("bn-foto"), [{ scale: 1.06 }, { scale: 1 }], 620);
        return;
    }
    const ora = numeri();
    if (ora.length === prima.length) ora.forEach((numero, k) => conta(numero, prima[k], 420));
}

export function voto(dove, testo) {
    const era = dove.textContent;
    if (era === testo) return;
    dove.textContent = testo;
    rolla(dove, era, 240);
}

export function leColonne() {
    tutti(".bn-barre > div").forEach((colonna, k) => {
        sale(colonna, k);
        muovi(colonna.querySelector("i"), [{ transform: "scaleY(0)" }, {}], 640, 120 + k * 60, MOLLA);
        rolla(colonna.querySelector("b"), null, 800);
    });
}

export function laGara() {
    tutti(".bn-modello").forEach((modello, k) => {
        sale(modello, k);
        const barra = modello.querySelector(".barretta > span");
        muovi(barra, [{ transform: "scaleX(0)", transformOrigin: "0 0" }, { transform: "none", transformOrigin: "0 0" }], 700, 160 + k * 70);
        let piena = barra.style.width === "100%";
        new MutationObserver(() => {
            const adesso = barra.style.width === "100%";
            if (adesso && !piena) muovi(modello, [{ transform: "scale(.94)" }, { transform: "scale(1.05)" }, {}], 620);
            piena = adesso;
        }).observe(barra, { attributeFilter: ["style"] });
    });
    const anello = document.querySelector(".bn-fatto");
    muovi(anello, [{ strokeDasharray: "0 100" }, {}], 900, 120);
    const quanto = document.querySelector("[data-modelli-togli-percento]");
    let era = null;
    new MutationObserver(() => {
        if (era !== null || !quanto.textContent) return;
        era = quanto.textContent;
        rolla(quanto, null, 900);
    }).observe(quanto, { childList: true, characterData: true, subtree: true });
}
