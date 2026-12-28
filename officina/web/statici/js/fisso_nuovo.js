import { movimentoAcceso } from "./comune.js";
import { fotinaViva } from "./fotina_viva.js";
import { ESCE, INSIEME, MOLLA, muovi } from "./moti.js";

const pagina = document.getElementById("fi");
const elenco = document.getElementById("fi-lavori");
const vuoto = elenco.querySelector(".fi-vuoto");
const titolo = pagina.querySelector("h1");
const chi = pagina.querySelector(".fi-chi");
const modulo = pagina.querySelector("form");
const spunta = document.getElementById("fi-spunta");
const righe = new Map();
const pausa = (ms) => new Promise((fatto) => setTimeout(fatto, ms));
let lavora = false;
let riposo = null;
let prima = true;
let via = false;

const fotina = fotinaViva(pagina.querySelector(".fv"), { lavora: () => lavora, umoreDiPartenza: "sonno" });

function desta() {
    pagina.classList.add("desta");
    clearTimeout(riposo);
    riposo = setTimeout(() => pagina.classList.remove("desta"), 5000);
}

function parole() {
    const righeDelTitolo = titolo.innerText.split("\n").filter(Boolean);
    titolo.replaceChildren(...righeDelTitolo.flatMap((riga, i) => [
        ...(i ? [document.createElement("br")] : []),
        ...riga.split(" ").flatMap((parola, k) => {
            const pezzo = document.createElement("span");
            pezzo.textContent = parola;
            return k ? [" ", pezzo] : [pezzo];
        }),
    ]));
    return [...titolo.querySelectorAll("span")];
}

function cifre(testo) {
    return [...testo].map((cifra) => {
        const posto = document.createElement("span");
        const scritta = document.createElement("b");
        posto.setAttribute("aria-hidden", "true");
        scritta.textContent = cifra;
        posto.append(scritta);
        return posto;
    });
}

function rulla(casella, testo) {
    const era = casella.dataset.testo || "";
    if (era === testo) return;
    casella.dataset.testo = testo;
    casella.setAttribute("aria-label", testo);
    const numeri = /%$/.test(testo);
    if (!numeri || !/%$/.test(era) || era.length !== testo.length || !movimentoAcceso()) {
        casella.replaceChildren(...(numeri ? cifre(testo) : [testo]));
        if (era) muovi(casella, [{ opacity: 0, transform: "translateY(14px)" }, {}], 420);
        return;
    }
    [...testo].forEach((cifra, i) => {
        if (cifra === era[i]) return;
        const posto = casella.children[i];
        const vecchia = posto.lastElementChild;
        posto.querySelectorAll(".va").forEach((altra) => altra.remove());
        const nuova = document.createElement("b");
        nuova.textContent = cifra;
        posto.append(nuova);
        vecchia.classList.add("va");
        muovi(vecchia, [{}, { transform: "translateY(-100%)", opacity: 0 }], 620, 0, INSIEME, "forwards").finished
            .then(() => vecchia.remove(), () => {});
        muovi(nuova, [{ transform: "translateY(100%)", opacity: 0 }, {}], 620, 0, INSIEME);
    });
}

function contaDaZero(casella, fino, attesa) {
    if (!movimentoAcceso()) return;
    const inizio = performance.now() + attesa;
    const scritto = casella.dataset.testo;
    const passo = (ora) => {
        if (!casella.isConnected || casella.dataset.testo !== scritto) return;
        const quota = Math.max(0, Math.min(1, (ora - inizio) / 1000));
        const numero = String(Math.round(fino * (1 - (1 - quota) ** 3))).padStart(String(fino).length, "0");
        [...numero].forEach((cifra, i) => { casella.children[i].firstChild.textContent = cifra; });
        if (quota < 1) requestAnimationFrame(passo);
    };
    requestAnimationFrame(passo);
}

function nuovaRiga(nome) {
    const li = document.createElement("li");
    const scritta = document.createElement("span");
    scritta.textContent = nome;
    const quanto = document.createElement("em");
    const barra = document.createElement("i");
    const pieno = document.createElement("s");
    barra.append(pieno);
    li.append(scritta, quanto, spunta.content.cloneNode(true), barra);
    return { li, quanto, pieno };
}

function festa() {
    fotina.cambia("felice");
    fotina.spingi("y", -430);
    fotina.spingi("k", 3.5);
    fotina.spingi("g", (Math.random() < .5 ? -1 : 1) * 60);
    setTimeout(() => { if (!via && fotina.umore() === "felice") fotina.cambia(lavora ? "" : "sonno"); }, 1100);
}

async function finisce(riga) {
    if (!riga.li.classList.contains("senza")) {
        rulla(riga.quanto, "100%");
        riga.pieno.style.transform = "none";
    }
    riga.li.classList.add("finito");
    festa();
    await pausa(movimentoAcceso() ? 2400 : 0);
    const alta = riga.li.offsetHeight;
    const chiude = muovi(riga.li, [{ height: `${alta}px` }, { height: 0, opacity: 0, paddingBlock: 0, marginBlock: 0 }], 560, 0, INSIEME, "forwards");
    await chiude?.finished.catch(() => {});
    riga.li.remove();
    mostraIlVuoto();
}

function mostraIlVuoto() {
    const serve = !lavora && elenco.children.length === 1;
    if (serve && vuoto.hidden) muovi(vuoto, [{ opacity: 0 }, {}], 560);
    vuoto.hidden = !serve;
}

function disegna(lavori) {
    const visti = new Set();
    lavori.forEach((l, i) => {
        visti.add(l.nome);
        let riga = righe.get(l.nome);
        const numero = typeof l.percento === "number";
        const nuova = !riga;
        if (nuova) {
            riga = nuovaRiga(l.nome);
            righe.set(l.nome, riga);
            elenco.append(riga.li);
            muovi(riga.li, [{ opacity: 0, transform: "translateX(46px)" }, {}], 560, (prima ? 620 : 0) + i * 90, ESCE);
        }
        rulla(riga.quanto, numero ? `${Math.round(l.percento)}%` : (l.detto || "in corso"));
        riga.li.classList.toggle("senza", !numero);
        riga.pieno.style.transform = `scaleX(${numero ? l.percento / 100 : 0})`;
        if (nuova && numero) {
            muovi(riga.pieno, [{ transform: "scaleX(0)" }, {}], 1100, (prima ? 760 : 140) + i * 90, INSIEME);
            contaDaZero(riga.quanto, Math.round(l.percento), (prima ? 700 : 80) + i * 90);
        }
    });
    lavora = lavori.length > 0;
    for (const [nome, riga] of righe) {
        if (visti.has(nome)) continue;
        righe.delete(nome);
        finisce(riga);
    }
    prima = false;
    mostraIlVuoto();
    if (fotina.umore() === "felice" || fotina.umore() === "segno") return;
    if (!lavora) fotina.cambia("sonno");
    else if (fotina.umore() === "sonno") fotina.sveglia();
}

async function libera(poi) {
    if (via) return;
    via = true;
    if (movimentoAcceso()) {
        fotina.parte();
        [...titolo.querySelectorAll("span"), ...elenco.children, chi, modulo].forEach((cosa, i) => {
            muovi(cosa, [{}, { opacity: 0, transform: "translateX(40px)" }], 260, i * 24, "ease-in", "forwards");
        });
        await pausa(700);
        fotina.cambia("segno");
    }
    poi();
}

async function guarda() {
    if (via) return;
    try {
        const stato = await fetch("/api/schermo");
        if (stato.status === 403 || (stato.ok && !(await stato.json()).collegato)) {
            libera(() => { location.href = "/"; });
            return;
        }
        const risposta = await fetch("/api/in-corso");
        if (risposta.ok) disegna((await risposta.json()).lavori || []);
    } catch {
        lavora = false;
    }
}

modulo.addEventListener("submit", (evento) => {
    evento.preventDefault();
    libera(() => modulo.submit());
});
for (const cosa of ["pointermove", "pointerdown", "keydown"]) document.addEventListener(cosa, desta, { passive: true });
parole().forEach((parola, i) => muovi(parola, [{ opacity: 0, transform: "translateY(.6em) rotate(4deg)" }, {}], 560, 260 + i * 55, MOLLA));
[chi, modulo].forEach((cosa) => muovi(cosa, [{ opacity: 0 }, {}], 420, 980));
desta();
guarda();
setInterval(guarda, 2000);
