import { movimentoAcceso } from "./comune.js";
import { arrivaInVolo, fotinaViva } from "./fotina_viva.js";
import { INSIEME, muovi, scuoti } from "./moti.js";

const pagina = document.getElementById("bl");
const modulo = document.getElementById("bl-modulo");
const campo = modulo.querySelector("input");
const windows = document.getElementById("bl-windows");
const occhio = document.getElementById("bl-occhio");
const detto = document.getElementById("bl-detto");
const dorme = "dorme" in pagina.dataset;
const fino = Date.now() + Number(pagina.dataset.attesa) * 1000;
const attesa = () => Math.max(0, Math.ceil((fino - Date.now()) / 1000));
const ponte = () => window.pywebview?.api;
const pausa = (ms) => new Promise((fatto) => setTimeout(fatto, ms));
let occupato = false;

const fotina = fotinaViva(pagina.querySelector(".fv"), {
    campo, attesa, umoreDiPartenza: dorme ? "sonno" : "", sonnecchia: !dorme,
});

const altri = () => [...pagina.children].filter((cosa) => !cosa.matches(".fv, h1, [hidden]"));

function di(testo, nota = false) {
    if (detto.textContent !== testo) {
        const prima = detto.textContent;
        detto.textContent = testo;
        if (testo && testo.slice(0, 12) !== prima.slice(0, 12)) muovi(detto, [{ opacity: 0, transform: "translateY(-8px)" }, {}], 260);
    }
    detto.classList.toggle("nota", nota);
}

function sbagliata() {
    fotina.no();
    scuoti(modulo);
    setTimeout(() => { if (fotina.umore() === "no") fotina.cambia(dorme ? "sonno" : ""); }, 950);
}

async function entra(vai) {
    if (movimentoAcceso()) {
        if (dorme) {
            di("Riapro l'archivio…", true);
            fotina.cambia("");
            fotina.spingi("y", -380);
            fotina.spingi("k", 3);
            await pausa(1300);
            di("");
        }
        fotina.parte();
        altri().forEach((cosa, i, tutte) => muovi(cosa, [{}, { opacity: 0, transform: "translateY(16px)" }], 240, (tutte.length - 1 - i) * 30, INSIEME, "forwards"));
        await pausa(620);
        fotina.cambia("segno");
        await pausa(90);
    }
    location.href = vai || "/";
}

async function chiedi(azione, seNo) {
    if (occupato || attesa() > 0) return;
    occupato = true;
    let esito;
    try {
        esito = await azione();
    } catch {
        esito = { errore: "Qualcosa è andato storto. Riprova." };
    }
    if (esito?.errore) {
        occupato = false;
        seNo(esito.errore);
        campo.focus();
        return;
    }
    await entra(esito?.vai);
}

modulo.addEventListener("submit", (evento) => {
    if (attesa() > 0) { evento.preventDefault(); return; }
    if (!ponte()?.rientra) return;
    evento.preventDefault();
    const scritta = campo.value;
    if (!scritta || occupato) return;
    campo.value = "";
    di(dorme ? "Riapro l'archivio…" : "", true);
    chiedi(() => ponte().rientra(scritta), (errore) => {
        di(errore === "La password non è giusta." ? "Non è quella. Riprova." : errore);
        sbagliata();
    });
});

windows?.addEventListener("click", () => {
    di("");
    fotina.cambia("guarda");
    fotina.spingi("y", -200);
    chiedi(() => ponte().rientra_con_windows(), (errore) => {
        fotina.cambia(dorme ? "sonno" : "");
        di(errore, true);
    });
});

occhio.addEventListener("click", () => {
    const mostra = campo.type === "password";
    campo.type = mostra ? "text" : "password";
    occhio.setAttribute("aria-pressed", String(mostra));
    occhio.setAttribute("aria-label", mostra ? "Nascondi la password" : "Mostra la password");
    campo.focus();
});

campo.addEventListener("input", () => {
    fotina.sveglia();
    fotina.spingi("y", 46);
    if (campo.value && attesa() <= 0) di("");
});

document.addEventListener("keydown", (evento) => {
    fotina.sveglia();
    if (evento.key === "Escape") {
        campo.value = "";
        if (attesa() <= 0) di("");
        campo.focus();
        return;
    }
    if (evento.getModifierState("CapsLock")) {
        if (evento.key.length === 1) di("Il blocco maiuscole è acceso.", true);
    } else if (detto.textContent.startsWith("Il blocco")) di("");
    const lettera = evento.key.length === 1 && !evento.ctrlKey && !evento.altKey && !evento.metaKey;
    if (lettera && !evento.target.closest("input, button") && attesa() <= 0) campo.focus();
});

function polso() {
    const secondi = attesa();
    if (secondi > 0) {
        pagina.classList.add("aspetta");
        const resta = secondi === 1 ? "un secondo" : `${secondi} secondi`;
        di(`Troppi tentativi sbagliati di fila. Riprova fra ${resta}.`);
    } else if (pagina.classList.contains("aspetta")) {
        pagina.classList.remove("aspetta");
        di("");
        fotina.spingi("y", -260);
        campo.focus();
    }
}

function mostraWindows() {
    if (windows && ponte()?.rientra_con_windows) windows.hidden = false;
}

mostraWindows();
altri().forEach((cosa, i) => muovi(cosa, [{ opacity: 0, transform: "translateY(18px)" }, {}], 420, (arrivaInVolo() ? 380 : 120) + i * 70));
window.addEventListener("pywebviewready", mostraWindows);
if ("sbagliata" in pagina.dataset) sbagliata();
polso();
setInterval(polso, 500);
