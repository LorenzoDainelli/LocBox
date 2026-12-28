import { movimentoAcceso } from "./comune.js";

export const ESCE = "cubic-bezier(.2, .8, .2, 1)";
export const MOLLA = "cubic-bezier(.34, 1.56, .64, 1)";
export const INSIEME = "cubic-bezier(.3, 0, .1, 1)";
export const CAMBIO = 360;
const LETTO = /^([\d.]+(?:,\d+)?)([^\d]*)$/;

export function muovi(cosa, passi, durata = 320, attesa = 0, curva = ESCE, fine = "backwards", altro = {}) {
    if (!cosa || !movimentoAcceso()) return null;
    return cosa.animate(passi, { duration: durata, delay: attesa, easing: curva, fill: fine, ...altro });
}

export const sale = (cosa, k = 0) => muovi(cosa, [{ opacity: 0, transform: "translateY(12px)" }, {}], 320, Math.min(k, 20) * 28);

export const saleInFila = (cose, passo = 1) => [...cose].forEach((cosa, k) => sale(cosa, Math.min(k, 18) * passo));

export function via(cosa, passi = [{}, { opacity: 0 }], durata = 180, curva = ESCE, attesa = 0) {
    const moto = cosa?.isConnected ? muovi(cosa, passi, durata, attesa, curva, "forwards") : null;
    if (!moto) {
        cosa?.remove();
        return Promise.resolve();
    }
    cosa.inert = true;
    return moto.finished.catch(() => {}).then(() => cosa.remove());
}

export const scuoti = (cosa) => muovi(cosa, [0, -9, 8, -6, 4, -2, 0].map((x) => ({ transform: `translateX(${x}px)` })), 480, 0, "linear", "none");

export function posti(cose, chiave) {
    return new Map([...cose].map((cosa) => [chiave(cosa), cosa.getBoundingClientRect()]));
}

export function scivola(era, cose, chiave, durata = 320) {
    if (!movimentoAcceso()) return;
    const ora = [...cose].map((cosa) => [cosa, era.get(chiave(cosa)), cosa.getBoundingClientRect()]);
    for (const [cosa, prima, dopo] of ora) {
        if (!prima || (Math.abs(prima.left - dopo.left) <= 1 && Math.abs(prima.top - dopo.top) <= 1)) continue;
        muovi(cosa, [{ translate: `${prima.left - dopo.left}px ${prima.top - dopo.top}px` }, { translate: "0px" }], durata, 0, ESCE, "none");
    }
}

export function rolla(cosa, prima = null, durata = 520) {
    if (!cosa || !movimentoAcceso()) return;
    const fine = cosa.textContent;
    const nuovo = fine.match(LETTO);
    const vecchio = prima === null ? null : prima.match(LETTO);
    if (!nuovo || prima === fine) return;
    if (prima !== null && (!vecchio || (vecchio[2] !== nuovo[2] && !/scatt/.test(nuovo[2])))) return;
    const valore = (testo) => Number(testo.replaceAll(".", "").replace(",", "."));
    const cifre = (nuovo[1].split(",")[1] || "").length;
    const da = vecchio ? valore(vecchio[1]) : 0;
    const a = valore(nuovo[1]);
    const inizio = performance.now();
    let mio = fine;
    const passo = (ora) => {
        if (!cosa.isConnected || cosa.textContent !== mio) return;
        const quota = Math.min(1, Math.max(0, ora - inizio) / durata);
        mio = quota === 1 ? fine : (da + (a - da) * (1 - (1 - quota) ** 3))
            .toLocaleString("it-IT", { minimumFractionDigits: cifre, maximumFractionDigits: cifre }) + nuovo[2];
        cosa.textContent = mio;
        if (quota < 1) requestAnimationFrame(passo);
    };
    requestAnimationFrame(passo);
}

export function copiaFerma(cosa) {
    const posto = cosa.getBoundingClientRect();
    const copia = cosa.cloneNode(true);
    copia.removeAttribute("id");
    copia.querySelectorAll("[id]").forEach((dentro) => dentro.removeAttribute("id"));
    copia.setAttribute("aria-hidden", "true");
    copia.inert = true;
    copia.classList.add("copia-in-volo");
    copia.style.cssText = `position:fixed;z-index:95;left:${posto.left}px;top:${posto.top}px;width:${posto.width}px;height:${posto.height}px;margin:0;pointer-events:none`;
    document.body.append(copia);
    return copia;
}

export function esceUnaCopia(cosa, passi, durata = 200, curva = ESCE) {
    if (!cosa || !cosa.offsetWidth || !movimentoAcceso()) return;
    const copia = cosa.cloneNode(true);
    copia.querySelectorAll("[id]").forEach((dentro) => dentro.removeAttribute("id"));
    copia.removeAttribute("id");
    Object.keys(copia.dataset).forEach((nome) => delete copia.dataset[nome]);
    const sorgenti = cosa.querySelectorAll("canvas");
    copia.querySelectorAll("canvas").forEach((tela, k) => tela.getContext("2d").drawImage(sorgenti[k], 0, 0));
    copia.setAttribute("aria-hidden", "true");
    copia.inert = true;
    copia.classList.add("esce-una-copia");
    const casa = cosa.offsetParent || document.body;
    const suo = cosa.getBoundingClientRect();
    const base = casa.getBoundingClientRect();
    const vestito = getComputedStyle(cosa);
    for (const nome of ["display", "background", "color", "padding", "gap", "border", "borderRadius", "boxShadow", "gridTemplateColumns", "flexDirection", "flexWrap", "alignItems", "justifyContent", "overflow"]) {
        copia.style[nome] = vestito[nome];
    }
    copia.style.boxSizing = "border-box";
    copia.style.cssText += `;position:absolute;right:auto;bottom:auto;margin:0;pointer-events:none;animation:none;left:${suo.left - base.left - casa.clientLeft + casa.scrollLeft}px;top:${suo.top - base.top - casa.clientTop + casa.scrollTop}px;width:${suo.width}px;height:${suo.height}px`;
    cosa.after(copia);
    muovi(copia, passi, durata, 0, curva, "forwards").finished.catch(() => {}).then(() => copia.remove());
}
