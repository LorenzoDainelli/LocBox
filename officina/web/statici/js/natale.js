import { movimentoAcceso } from "./comune.js";

const QUANTE = 12;
const RICORDO = "natale.sacco";

function estrai() {
    let sacco = {};
    try { sacco = JSON.parse(localStorage.getItem(RICORDO)) || {}; } catch { sacco = {}; }
    const ultima = Number.isInteger(sacco.ultima) ? sacco.ultima : -1;
    const buona = (i) => Number.isInteger(i) && i >= 0 && i < QUANTE && i !== ultima;
    let restano = Array.isArray(sacco.restano) ? sacco.restano.filter(buona) : [];
    if (!restano.length) {
        restano = Array.from({ length: QUANTE }, (_, i) => i).filter(buona);
        for (let i = restano.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [restano[i], restano[j]] = [restano[j], restano[i]];
        }
    }
    const scena = restano.pop();
    try { localStorage.setItem(RICORDO, JSON.stringify({ ultima: scena, restano })); } catch { return scena; }
    return scena;
}

function monta(palco) {
    const tela = document.createElement("canvas");
    tela.setAttribute("role", "img");
    palco.append(tela);
    const operaio = new Worker(palco.dataset.natale, { type: "module" });
    const fuori = tela.transferControlToOffscreen();
    operaio.postMessage({ tela: fuori }, [fuori]);
    operaio.onmessage = ({ data }) => {
        if (data.nome) tela.setAttribute("aria-label", `Scena di Natale: ${data.nome}`);
        if (data.cura) tela.style.cursor = data.cura;
    };
    operaio.onerror = () => { operaio.terminate(); tela.remove(); };
    const manda = (ordine) => operaio.postMessage(ordine);
    const buio = () => Number((getComputedStyle(palco).backgroundColor.match(/[\d.]+/) || [0])[0]) < 90;
    const parti = () => manda(document.hidden ? { k: "ferma" } : { k: "va", scuro: buio(), quieto: !movimentoAcceso() });
    manda({ k: "scena", i: estrai() });
    new ResizeObserver(() => {
        manda({ k: "misura", w: palco.clientWidth, h: palco.clientHeight, d: Math.min(2, devicePixelRatio || 1) });
        parti();
    }).observe(palco);
    const punto = (evento) => {
        const r = tela.getBoundingClientRect();
        return { x: evento.clientX - r.left, y: evento.clientY - r.top, t: evento.timeStamp };
    };
    tela.addEventListener("pointermove", (evento) => manda({ k: "topo", ...punto(evento) }));
    tela.addEventListener("pointerleave", () => manda({ k: "via" }));
    tela.addEventListener("pointercancel", () => manda({ k: "via" }));
    tela.addEventListener("pointerdown", (evento) => { if (!evento.button) manda({ k: "giu", ...punto(evento) }); });
    document.addEventListener("visibilitychange", parti);
    addEventListener("pagehide", () => manda({ k: "ferma" }));
    addEventListener("pageshow", parti);
    for (const domanda of ["(prefers-color-scheme: dark)", "(prefers-reduced-motion: reduce)"]) {
        matchMedia(domanda).addEventListener("change", parti);
    }
}

const palco = document.querySelector("[data-natale]");
if (palco && window.Worker && HTMLCanvasElement.prototype.transferControlToOffscreen) {
    const via = () => monta(palco);
    if (document.prerendering) document.addEventListener("prerenderingchange", via, { once: true });
    else requestIdleCallback(via, { timeout: 800 });
}
