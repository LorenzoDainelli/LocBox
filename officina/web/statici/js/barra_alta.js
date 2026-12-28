import { movimentoAcceso, qualcosaSopraLaPagina, siStaScrivendo } from "./comune.js";
import { INSIEME, MOLLA, muovi } from "./moti.js";

const ENTRA = "cubic-bezier(.22, 1, .36, 1)";
const lancia = document.getElementById("al-lancia");
const tutto = document.getElementById("al-tutto");
const lavori = document.getElementById("al-lavori");
const giro = lavori.querySelector(".al-giro");
const tendina = document.getElementById("al-lavori-elenco");
const voci = [...tutto.querySelectorAll(".al-v")];
let chiusura = null;
let scritto = "";
let ultimaLettera = 0;

const aperto = () => lancia.getAttribute("aria-expanded") === "true";

function anima(el, passi, d, r = 0) {
    if (!movimentoAcceso()) return null;
    return el.animate(passi, { duration: d, delay: r, easing: ENTRA, fill: "backwards" });
}

function apri() {
    chiusura?.cancel();
    chiusura = null;
    tutto.hidden = false;
    lancia.setAttribute("aria-expanded", "true");
    scritto = "";
    anima(tutto, [{ opacity: 0 }, { opacity: 1 }], 160);
    tutto.querySelectorAll("section").forEach((colonna, i) => {
        [...colonna.children].forEach((el, j) => anima(el, [
            { opacity: 0, transform: "translateY(14px)" }, { opacity: 1, transform: "none" },
        ], 320, i * 40 + j * 24));
    });
    (voci.find((v) => v.classList.contains("qui")) || voci[0])?.focus({ preventScroll: true });
}

function chiudi(fuoco = true) {
    if (!aperto()) return;
    lancia.setAttribute("aria-expanded", "false");
    if (fuoco) lancia.focus({ preventScroll: true });
    chiusura = anima(tutto, [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateY(-8px)" }], 160);
    if (!chiusura) { tutto.hidden = true; return; }
    chiusura.onfinish = () => { tutto.hidden = true; chiusura = null; };
}

function mostraLavori(si) {
    tendina.hidden = !si;
    giro.setAttribute("aria-expanded", String(si));
    if (si) anima(tendina, [{ opacity: 0, transform: "translateY(-6px)" }, { opacity: 1, transform: "none" }], 200);
}

function accanto(da, tasto) {
    const r = da.getBoundingClientRect();
    if (tasto === "ArrowDown" || tasto === "ArrowUp") {
        const passo = tasto === "ArrowDown" ? 1 : -1;
        return voci[(voci.indexOf(da) + passo + voci.length) % voci.length];
    }
    const verso = tasto === "ArrowRight" ? 1 : -1;
    return voci.filter((v) => (v.getBoundingClientRect().left - r.left) * verso > 8)
        .sort((a, b) => {
            const lontano = (v) => {
                const q = v.getBoundingClientRect();
                return Math.abs(q.left - r.left) * 4 + Math.abs(q.top - r.top);
            };
            return lontano(a) - lontano(b);
        })[0] || da;
}

lancia.addEventListener("click", () => (aperto() ? chiudi() : apri()));
giro.addEventListener("click", () => {
    const righe = tendina.querySelectorAll(".un-lavoro");
    if (righe.length === 1) righe[0].click();
    else mostraLavori(tendina.hidden);
});
tutto.addEventListener("click", (evento) => {
    if (evento.target.closest("[data-apri-albero], [data-apri-novita]")) chiudi(false);
    else if (!evento.target.closest("a")) chiudi();
});
document.addEventListener("pointerdown", (evento) => {
    if (!tendina.hidden && !lavori.contains(evento.target)) mostraLavori(false);
});

document.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape" && (aperto() || !tendina.hidden)) {
        evento.preventDefault();
        evento.stopImmediatePropagation();
        if (aperto()) chiudi(); else mostraLavori(false);
        return;
    }
    if (!aperto()) return;
    if (evento.ctrlKey || evento.metaKey || evento.altKey || siStaScrivendo(evento.target)) return;
    if (evento.key.startsWith("Arrow")) {
        evento.preventDefault();
        evento.stopImmediatePropagation();
        const da = voci.includes(document.activeElement) ? document.activeElement : voci[0];
        accanto(da, evento.key)?.focus();
    } else if (/^\p{L}$/u.test(evento.key)) {
        evento.preventDefault();
        evento.stopImmediatePropagation();
        scritto = (evento.timeStamp - ultimaLettera > 900 ? "" : scritto) + evento.key.toLowerCase();
        ultimaLettera = evento.timeStamp;
        voci.find((v) => v.querySelector(".al-n").textContent.toLowerCase().startsWith(scritto))?.focus();
    }
}, true);

document.addEventListener("keydown", (evento) => {
    if (evento.defaultPrevented || evento.repeat || evento.ctrlKey || evento.metaKey || evento.altKey) return;
    if (evento.key.toLowerCase() !== "m" || siStaScrivendo(evento.target) || qualcosaSopraLaPagina()) return;
    if (document.querySelector("dialog[open]")) return;
    apri();
});

const VISTO = "al.lavori";
const FATTO = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
let numero = null;
let primo = "";
let orologio = 0;
let giri = 0;

function onda(dopo = 0) {
    muovi(giro, [{ opacity: .8, transform: "scale(1)" }, { opacity: 0, transform: "scale(1.75)" }], 720, dopo, undefined, "none", { pseudoElement: "::after" });
}

function ricorda(si) {
    try { sessionStorage.setItem(VISTO, si ? "1" : ""); } catch (errore) { return; }
}

function conta(fino) {
    cancelAnimationFrame(giri);
    const scritta = giro.firstElementChild;
    const da = numero;
    numero = fino;
    if (da === null || !movimentoAcceso() || Math.abs(fino - da) < 2) {
        scritta.textContent = `${fino}%`;
        return;
    }
    const inizio = performance.now();
    const passo = (ora) => {
        const quota = Math.min(1, Math.max(0, ora - inizio) / 600);
        scritta.textContent = `${Math.round(da + (fino - da) * (1 - (1 - quota) ** 3))}%`;
        if (quota < 1) giri = requestAnimationFrame(passo);
    };
    giri = requestAnimationFrame(passo);
}

function entraIlGiro(quanto) {
    let gia = false;
    try { gia = sessionStorage.getItem(VISTO) === "1"; } catch (errore) { gia = false; }
    ricorda(true);
    if (gia) return;
    muovi(giro, [{ transform: "scale(0) rotate(-120deg)", opacity: 0 }, { transform: "none", opacity: 1 }], 620, 100, MOLLA);
    if (quanto !== null) muovi(giro, [{ "--al-q": "0%" }, { "--al-q": `${quanto}%` }], 900, 320, INSIEME);
    onda(460);
}

function esceIlGiro() {
    if (lavori.hidden || orologio) return;
    ricorda(false);
    mostraLavori(false);
    cancelAnimationFrame(giri);
    const bene = numero === null || numero >= 90;
    const via = () => {
        const moto = muovi(giro, [{}, { transform: "scale(0)", opacity: 0 }], 260, 0, INSIEME, "forwards");
        const fine = () => { moto?.cancel(); lavori.hidden = true; numero = null; orologio = 0; giro.firstElementChild.textContent = ""; };
        if (moto) moto.finished.then(fine, () => {});
        else fine();
    };
    if (!bene || !movimentoAcceso()) {
        via();
        return;
    }
    giro.classList.remove("senza");
    giro.style.setProperty("--al-q", "100%");
    giro.firstElementChild.innerHTML = FATTO;
    muovi(giro.firstElementChild, [{ transform: "scale(0)" }, { transform: "none" }], 420, 200, MOLLA);
    onda(320);
    orologio = setTimeout(via, 1300);
}

document.addEventListener("lavori-in-corso", ({ detail }) => {
    if (!detail.length) {
        esceIlGiro();
        return;
    }
    clearTimeout(orologio);
    if (orologio) giro.getAnimations().forEach((moto) => moto instanceof CSSAnimation || moto.cancel());
    orologio = 0;
    const nasce = lavori.hidden;
    lavori.hidden = false;
    const quanto = detail[0].percento == null ? null : Math.round(detail[0].percento);
    giro.classList.toggle("senza", quanto === null);
    if (quanto === null) {
        cancelAnimationFrame(giri);
        numero = null;
        giro.style.removeProperty("--al-q");
        giro.firstElementChild.textContent = detail.length;
    } else {
        giro.style.setProperty("--al-q", `${quanto}%`);
        conta(quanto);
    }
    if (nasce) entraIlGiro(quanto);
    else if (primo !== detail[0].nome) onda();
    primo = detail[0].nome;
    giro.setAttribute("aria-label", detail.map((l) => (l.percento == null ? l.nome : `${l.nome}: ${l.percento}%`)).join(", "));
});
addEventListener("pagehide", () => { tutto.hidden = true; lancia.setAttribute("aria-expanded", "false"); });
