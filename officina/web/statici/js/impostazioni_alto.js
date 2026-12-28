import { comeSiScorre } from "./comune.js";
import { INSIEME, MOLLA, esceUnaCopia, muovi, posti, saleInFila, scivola, scuoti } from "./moti.js";
import { neiDettagli } from "./dettagli_tecnici.js";
import { seguiIModelli } from "./modelli_in_corso.js";

const pagina = document.getElementById("pagina-impostazioni");
const sezioni = [...pagina.querySelectorAll("[data-im-s]")];
const voci = [...document.querySelectorAll("[data-im-vai]")];
const niente = document.getElementById("imp-niente");
const casella = document.querySelector("#apri-lente .cerca-frase");
const VECCHIE = {
    c1: "programma", c2: "foto-e-video", c3: "aspetto", c4: "foto-e-video", c5: "copie-e-dati", c6: "sicurezza", c7: "programma", novita: "programma",
};
const semplice = (testo) => testo.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");

let adesso = sezioni[0];
let modelliChiesti = false;

async function modelli() {
    if (modelliChiesti) return;
    modelliChiesti = true;
    const dove = pagina.querySelector("[data-im-modelli]");
    try {
        const risposta = await fetch("/impostazioni/modelli");
        if (!risposta.ok) throw new Error();
        dove.innerHTML = await risposta.text();
        seguiIModelli();
        saleInFila(dove.children);
    } catch {
        modelliChiesti = false;
        dove.querySelector("small").textContent = "Non riesco a leggere i modelli. Riapri questa pagina.";
    }
}

function entra(sezione, verso, primo = false) {
    const da = verso ? `translateX(${verso * 34}px)` : "translateY(16px)";
    sezione.querySelectorAll(".im-g").forEach((gruppo, g) => {
        gruppo.querySelectorAll(":scope > h2, .im-r").forEach((riga, k) => {
            muovi(riga, [{ opacity: 0, transform: da }, {}], primo ? 460 : 380, (primo ? 80 : 20) + g * 46 + Math.min(k, 16) * 22);
        });
    });
    sezione.querySelectorAll(".im-sopra-tasti, .im-tastiera > div, .tk-riga").forEach((riga, k) => {
        if (k < 40) muovi(riga, [{ opacity: 0, transform: da }, {}], 380, Math.min(k, 16) * 18);
    });
    sezione.querySelectorAll(".im-tinte button").forEach((tinta, k) => muovi(tinta, [{ opacity: 0, scale: ".3" }, {}], 420, 60 + k * 26, MOLLA));
    sezione.querySelectorAll(".im-punto").forEach((punto, k) => muovi(punto, [{ scale: "0" }, { scale: "1" }], 420, 220 + k * 80, MOLLA));
}

function mostra(sezione, scrivi = true) {
    const verso = Math.sign(sezioni.indexOf(sezione) - sezioni.indexOf(adesso));
    const cambia = adesso !== sezione && !adesso.hidden;
    if (cambia) esceUnaCopia(adesso, [{}, { opacity: 0, transform: `translateX(${-verso * 22}px)` }], 150);
    adesso = sezione;
    sezioni.forEach((altra) => { altra.hidden = altra !== sezione; });
    voci.forEach((voce) => {
        if (voce.dataset.imVai === sezione.id) voce.setAttribute("aria-current", "page");
        else voce.removeAttribute("aria-current");
    });
    if (cambia) entra(sezione, verso);
    if (sezione.id === "foto-e-video") modelli();
    if (scrivi) history.replaceState(null, "", `#${sezione.id}`);
    pagina.closest(".zona-principale").scrollTo(0, 0);
}

function vaiA(indirizzo) {
    const quale = decodeURIComponent((indirizzo || "").replace(/^#/, ""));
    if (neiDettagli(quale)) {
        mostra(document.getElementById("programma"), false);
        return;
    }
    const punto = !quale ? null : document.getElementById(VECCHIE[quale] || quale);
    const sezione = punto?.closest("[data-im-s]");
    mostra(sezione || sezioni[0], false);
    if (!sezione || punto === sezione) return;
    if (punto.matches("details")) punto.open = true;
    punto.scrollIntoView({ block: "center", behavior: comeSiScorre() });
    const riga = punto.closest(".im-r");
    if (!riga) return;
    riga.classList.add("im-ecco");
    setTimeout(() => riga.classList.remove("im-ecco"), 1500);
}

function siSpostano(vive, erano, quali) {
    let nuove = 0;
    const viste = vive.filter((riga) => riga.offsetWidth);
    scivola(erano, viste, (riga) => quali.get(riga), 360);
    viste.filter((riga) => !erano.has(quali.get(riga))).forEach((riga) => {
        muovi(riga, [{ opacity: 0, transform: "translateY(14px)" }, {}], 340, Math.min(nuove++, 12) * 24);
    });
}

function cerca() {
    const parole = semplice(casella.value.trim()).split(/\s+/).filter(Boolean);
    const vive = [...pagina.querySelectorAll(".im-s:not(.esce-una-copia) :is([data-im-r], .im-g > h2)")];
    const quali = new Map(vive.map((riga, k) => [riga, k]));
    const erano = new Map([...posti(vive, (riga) => quali.get(riga))].filter(([, forma]) => forma.width));
    pagina.classList.toggle("im-cerca", parole.length > 0);
    document.querySelector(".im-barra").classList.toggle("im-ferma", parole.length > 0);
    pagina.querySelectorAll("[data-im-r]").forEach((riga) => {
        const testo = semplice(`${riga.textContent} ${riga.dataset.parole || ""}`);
        riga.classList.toggle("im-fuori", !parole.every((parola) => testo.includes(parola)));
    });
    pagina.querySelectorAll(".im-g").forEach((gruppo) => {
        gruppo.classList.toggle("im-fuori", !gruppo.querySelector("[data-im-r]:not(.im-fuori, [hidden])"));
    });
    if (!parole.length) {
        niente.hidden = true;
        mostra(adesso, false);
        siSpostano(vive, erano, quali);
        return;
    }
    sezioni.forEach((sezione) => { sezione.hidden = !sezione.querySelector("[data-im-r]:not(.im-fuori, [hidden])"); });
    modelli();
    siSpostano(vive, erano, quali);
    niente.hidden = sezioni.some((sezione) => !sezione.hidden);
    niente.querySelector("span").textContent = casella.value.trim();
}

function vuotaLaRicerca() {
    if (!pagina.classList.contains("im-cerca")) return;
    casella.value = "";
    cerca();
}

voci.forEach((voce) => voce.addEventListener("click", (evento) => {
    evento.preventDefault();
    vuotaLaRicerca();
    mostra(document.getElementById(voce.dataset.imVai));
}));
window.addEventListener("hashchange", () => vaiA(location.hash));

casella.setAttribute("aria-label", "Cerca un'impostazione");
casella.addEventListener("input", cerca);
casella.form.addEventListener("submit", (evento) => { evento.preventDefault(); evento.stopImmediatePropagation(); }, true);

const accesa = (fila) => [...fila.querySelectorAll("button")].findIndex((b) => b.matches(".piena"));

function segna(fila) {
    const quale = accesa(fila);
    fila.style.setProperty("--k", Math.max(0, quale));
    fila.classList.toggle("im-nessuna", quale < 0);
    fila.querySelectorAll("button").forEach((b, i) => b.setAttribute("aria-pressed", String(i === quale)));
}

pagina.querySelectorAll("[data-im-vista]").forEach((fila) => {
    const tasti = [...fila.querySelectorAll("button")];
    const metti = (valore) => tasti.forEach((b) => b.classList.toggle("piena", b.dataset.valore === valore));
    let scritta = null;
    try { scritta = localStorage.getItem(fila.dataset.imVista); } catch { scritta = null; }
    metti(tasti.some((b) => b.dataset.valore === scritta) ? scritta : tasti[0].dataset.valore);
    fila.addEventListener("click", (evento) => {
        const tasto = evento.target.closest("button");
        if (!tasto) return;
        try {
            localStorage.setItem(fila.dataset.imVista, tasto.dataset.valore);
            metti(tasto.dataset.valore);
        } catch {
            fila.closest("[data-im-r]").querySelector(".im-dice p").append(" · non riesco a salvarlo");
        }
    });
});

pagina.querySelectorAll(".im-fila").forEach((fila) => {
    segna(fila);
    fila.addEventListener("click", () => {
        segna(fila);
        const riga = fila.closest("[data-im-r]");
        const note = riga.dataset.imNote && JSON.parse(riga.dataset.imNote);
        const valore = fila.querySelector(".piena")?.dataset.valore;
        const nota = riga.querySelector(".im-dice small");
        if (!note?.[valore] || nota.textContent === note[valore]) return;
        nota.textContent = note[valore];
        muovi(nota, [{ opacity: 0, transform: "translateY(6px)" }, {}], 260);
    });
});
pagina.querySelectorAll("[data-im-spenta] .im-fila").forEach((fila) => { fila.inert = true; });
pagina.querySelectorAll("[data-im-serve]").forEach((riga) => {
    const chi = pagina.querySelector(`.commuta[data-chiave="${riga.dataset.imServe}"]`);
    const guarda = () => { riga.querySelector(".im-fila").inert = !chi.classList.contains("acceso"); };
    chi.addEventListener("click", guarda);
    guarda();
});

pagina.addEventListener("click", (evento) => {
    const testa = evento.target.closest(".im-cas > summary");
    if (!testa) return;
    const cassetto = testa.parentElement;
    if (!cassetto.open) return;
    const dentro = cassetto.querySelector(".im-dentro");
    const righe = [...pagina.querySelectorAll(".im-s:not([hidden]) :is([data-im-r], .im-g > h2)")];
    const erano = posti(righe, (riga) => riga);
    cassetto.addEventListener("toggle", () => scivola(erano, righe, (riga) => riga, 360), { once: true });
    const copia = dentro.cloneNode(true);
    copia.querySelectorAll("[id]").forEach((cosa) => cosa.removeAttribute("id"));
    copia.inert = true;
    copia.setAttribute("aria-hidden", "true");
    const casa = pagina.getBoundingClientRect();
    const suo = dentro.getBoundingClientRect();
    copia.classList.add("im-scia");
    copia.style.cssText = `left:${suo.left - casa.left}px;top:${suo.top - casa.top}px;width:${suo.width}px`;
    pagina.append(copia);
    const moto = muovi(copia, [{}, { opacity: 0, transform: "translateY(-10px)" }], 180, 0, INSIEME, "forwards");
    if (moto) moto.finished.catch(() => {}).then(() => copia.remove());
    else copia.remove();
});
pagina.addEventListener("toggle", (evento) => {
    if (evento.target.matches(".im-cas[open]")) saleInFila(evento.target.querySelector(".im-dentro").children);
}, true);
pagina.addEventListener("invalid", (evento) => scuoti(evento.target), true);

vaiA(location.hash);
entra(adesso, 0, true);
requestAnimationFrame(() => pagina.classList.add("im-pronta"));
