import { movimentoAcceso } from "./comune.js";
import { fotinaViva } from "./fotina_viva.js";

const pagina = document.getElementById("fi");
const elenco = document.getElementById("fi-lavori");
const vuoto = elenco.querySelector(".fi-vuoto");
const righe = new Map();
let lavora = false;
let riposo = null;

const fotina = fotinaViva(pagina.querySelector(".fv"), { lavora: () => lavora, umoreDiPartenza: "sonno" });

function desta() {
    pagina.classList.add("desta");
    clearTimeout(riposo);
    riposo = setTimeout(() => pagina.classList.remove("desta"), 4000);
}

function appare(el, r = 0) {
    if (!movimentoAcceso()) return;
    el.animate([{ opacity: 0, transform: "translateX(46px)" }, { opacity: 1, transform: "none" }],
        { duration: 560, delay: r, easing: "cubic-bezier(.22, 1, .36, 1)", fill: "backwards" });
}

function nuovaRiga(nome) {
    const li = document.createElement("li");
    const scritta = document.createElement("span");
    scritta.textContent = nome;
    const quanto = document.createElement("em");
    const barra = document.createElement("i");
    const pieno = document.createElement("s");
    barra.append(pieno);
    li.append(scritta, quanto, barra);
    return { li, quanto, pieno };
}

function disegna(lavori) {
    const visti = new Set();
    lavori.forEach((l, i) => {
        visti.add(l.nome);
        let riga = righe.get(l.nome);
        if (!riga) {
            riga = nuovaRiga(l.nome);
            righe.set(l.nome, riga);
            elenco.append(riga.li);
            appare(riga.li, i * 90);
        }
        const numero = typeof l.percento === "number";
        const testo = numero ? `${l.percento}%` : (l.detto || "in corso");
        if (riga.quanto.textContent !== testo) riga.quanto.textContent = testo;
        riga.li.classList.toggle("senza", !numero);
        riga.pieno.style.transform = `scaleX(${numero ? l.percento / 100 : 0})`;
    });
    let finiti = 0;
    for (const [nome, riga] of righe) {
        if (visti.has(nome)) continue;
        righe.delete(nome);
        riga.li.remove();
        finiti += 1;
    }
    lavora = lavori.length > 0;
    vuoto.hidden = lavora;
    if (!lavora) fotina.cambia("sonno");
    else if (fotina.umore() === "sonno") fotina.sveglia();
    if (finiti && lavora) fotina.salta();
}

async function guarda() {
    try {
        const stato = await fetch("/api/schermo");
        if (stato.status === 403 || (stato.ok && !(await stato.json()).collegato)) {
            location.href = "/";
            return;
        }
        const risposta = await fetch("/api/in-corso");
        if (risposta.ok) disegna((await risposta.json()).lavori || []);
    } catch {
        lavora = false;
    }
}

for (const cosa of ["pointermove", "pointerdown", "keydown"]) document.addEventListener(cosa, desta, { passive: true });
desta();
guarda();
setInterval(guarda, 2000);
