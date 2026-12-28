import { movimentoAcceso, qualcosaSopraLaPagina, siStaScrivendo } from "./comune.js";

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
giro.addEventListener("click", () => mostraLavori(tendina.hidden));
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

document.addEventListener("lavori-in-corso", ({ detail }) => {
    lavori.hidden = !detail.length;
    if (!detail.length) { mostraLavori(false); return; }
    const noti = detail.map((l) => l.percento).filter((p) => p != null);
    const quanto = noti.length ? Math.round(noti.reduce((a, b) => a + b, 0) / noti.length) : null;
    giro.classList.toggle("senza", quanto === null);
    if (quanto === null) giro.style.removeProperty("--al-q");
    else giro.style.setProperty("--al-q", `${quanto}%`);
    giro.firstElementChild.textContent = quanto === null ? detail.length : `${quanto}%`;
    giro.setAttribute("aria-label", detail.map((l) => (l.percento == null ? l.nome : `${l.nome}: ${l.percento}%`)).join(", "));
});
addEventListener("pagehide", () => { tutto.hidden = true; lancia.setAttribute("aria-expanded", "false"); });
