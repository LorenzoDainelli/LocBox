import { leggiDatiIncorporati, manda } from "/statici/js/comune.js";
import { aParole, aggiorna, combinazione, pezzi, tastiDi } from "/statici/js/tasti.js";
import { MOLLA, muovi, posti, saleInFila, scivola } from "/statici/js/moti.js";

const dati = leggiDatiIncorporati("dati-tasti-pagina");
const elenco = document.querySelector("[data-tasti-elenco]");
const detto = document.querySelector("[data-tasti-detto]");
const tastiera = document.querySelector("[data-tasti-tastiera]");
const sceltaZona = document.querySelector("[data-tasti-zona]");
const mostraTutti = document.querySelector("[data-tasti-mostra-tutti]");
const QUANTI_PER_COMANDO = 4;
const FILE = [
    "1 2 3 4 5 6 7 8 9 0 ? = Backspace:2",
    "Tab:1.5 Q W E R T Y U I O P [ ] +",
    "A S D F G H J K L / _ - Enter:2",
    "Shift:1.5 Z X C V B N M Home End PageUp PageDown Delete",
    "Ctrl:1.3 Alt:1.3 Space:5 ArrowLeft ArrowDown ArrowUp ArrowRight Mouse4:1.7 Mouse5:1.7",
];
const CORTI = { Backspace: "Canc. ←", PageUp: "Pag↑", PageDown: "Pag↓", Mouse4: "Mouse ←", Mouse5: "Mouse →", Shift: "Maiusc" };

let cambiati = new Set(dati ? dati.cambiati : []);
let ascolto = null;
let tastoScelto = "";

const comandi = new Map();
if (dati) dati.zone.forEach((zona) => zona.comandi.forEach((c) => comandi.set(c.id, { ...c, zona: zona.zona, nomeZona: zona.nome })));

function crea(tag, classe, testo) {
    const pezzo = document.createElement(tag);
    if (classe) pezzo.className = classe;
    if (testo !== undefined) pezzo.textContent = testo;
    return pezzo;
}

function bottone(testo, quando) {
    const b = crea("button", "tasto-comando piccolo nudo", testo);
    b.type = "button";
    b.addEventListener("click", quando);
    return b;
}

function di(testo, male = false) {
    if (!detto) return;
    detto.textContent = testo;
    if (testo) muovi(detto, [{ opacity: 0, transform: "translateY(6px)" }, {}], 260);
    detto.classList.toggle("tk-male", male);
}

function chiLoUsa(id, combo) {
    const mio = comandi.get(id);
    for (const altro of comandi.values()) {
        if (altro.id !== id && altro.zona === mio.zona && tastiDi(altro.id).includes(combo)) return altro;
    }
    return null;
}

async function salva(id, tasti, togli = false) {
    try {
        const risposta = await manda("/api/tasti", { id, tasti, togli_dagli_altri: togli });
        cambiati = new Set(risposta.cambiati);
        aggiorna(risposta.tasti);
        di("Salvato.");
    } catch (errore) {
        di(errore.message, true);
    }
    ascolto = null;
    disegna();
}

function smettiDiAscoltare() {
    ascolto = null;
    disegna();
}

function riga(comando) {
    const r = crea("div", "tk-riga");
    r.dataset.comando = comando.id;
    r.append(crea("div", "tk-nome", comando.nome));
    const tasti = crea("div", "tk-tasti");
    tastiDi(comando.id).forEach((combo) => {
        const pezzo = crea("span", "pillola tk-tasto");
        pezzo.append(crea("kbd", "", aParole(combo)));
        if (!comando.fisso) {
            const via = crea("button", "", "×");
            via.type = "button";
            via.title = `Togli ${aParole(combo)}`;
            via.setAttribute("aria-label", `Togli ${aParole(combo)}`);
            via.addEventListener("click", () => salva(comando.id, tastiDi(comando.id).filter((t) => t !== combo)));
            pezzo.append(via);
        }
        tasti.append(pezzo);
    });
    if (!tastiDi(comando.id).length) tasti.append(crea("span", "tk-fisso", "nessun tasto"));
    r.append(tasti);
    const azioni = crea("div", "tk-azioni");
    if (comando.fisso) {
        azioni.append(crea("span", "minuscolo tk-fisso", "non si cambia"));
    } else if (ascolto && ascolto.id === comando.id && !ascolto.domanda) {
        azioni.append(crea("span", "tk-ascolta", "Premi il tasto…"));
        azioni.append(bottone("Annulla", smettiDiAscoltare));
    } else {
        const aggiungi = bottone(tastiera ? "+" : "Aggiungi tasto", () => { ascolto = { id: comando.id }; di(""); disegna(); });
        if (tastiera) aggiungi.setAttribute("aria-label", `Aggiungi un tasto a «${comando.nome}»`);
        aggiungi.disabled = tastiDi(comando.id).length >= QUANTI_PER_COMANDO;
        if (aggiungi.disabled) aggiungi.title = `Al massimo ${QUANTI_PER_COMANDO} tasti per comando`;
        azioni.append(aggiungi);
        if (cambiati.has(comando.id)) azioni.append(bottone("Di partenza", () => prova(comando.id, null)));
    }
    r.append(azioni);
    if (ascolto && ascolto.id === comando.id && ascolto.domanda) {
        const { combo, altro, tasti } = ascolto.domanda;
        const domanda = crea("div", "tk-domanda");
        domanda.append(crea("span", "", `«${aParole(combo)}» lo usa già «${altro.nome}». `));
        domanda.append(bottone("Usalo qui e toglilo da là", () => salva(comando.id, tasti, true)));
        domanda.append(bottone("Annulla", smettiDiAscoltare));
        r.append(domanda);
    }
    return r;
}

const usaIlTasto = (id, tasto) => tastiDi(id).some((combo) => pezzi(combo).includes(tasto));

function disegnaLaTastiera(zona) {
    const usati = new Set(zona.comandi.flatMap((c) => tastiDi(c.id).flatMap(pezzi)));
    tastiera.replaceChildren(...FILE.map((fila) => {
        const pezzo = crea("div");
        fila.split(" ").forEach((voce) => {
            const [tasto, larga] = voce.split(":");
            const b = crea("button", usati.has(tasto) ? "im-usa" : "", CORTI[tasto] || aParole(tasto));
            b.type = "button";
            b.dataset.tasto = tasto;
            b.disabled = !usati.has(tasto);
            b.style.flexGrow = larga || 1;
            b.setAttribute("aria-pressed", String(tasto === tastoScelto));
            b.addEventListener("click", () => {
                tastoScelto = tasto === tastoScelto ? "" : tasto;
                disegna();
                const premuto = [...tastiera.querySelectorAll("button")].find((uno) => uno.dataset.tasto === tasto);
                muovi(premuto, [{ opacity: .4, scale: ".82" }, {}], 340, 0, MOLLA);
                premuto.focus({ preventScroll: true });
            });
            pezzo.append(b);
        });
        return pezzo;
    }));
    mostraTutti.hidden = !tastoScelto;
}

function zoneDaDisegnare() {
    if (!tastiera) return dati.zone;
    const zona = dati.zone.find((una) => una.zona === sceltaZona.value) || dati.zone[0];
    disegnaLaTastiera(zona);
    return [{ ...zona, comandi: zona.comandi.filter((c) => !tastoScelto || usaIlTasto(c.id, tastoScelto)) }];
}

function disegna() {
    if (!dati || !elenco) return;
    const zone = zoneDaDisegnare().map((zona) => {
        const blocco = crea("div", "riquadro tk-zona");
        blocco.dataset.zona = zona.zona;
        blocco.append(crea("h3", "", zona.nome));
        zona.comandi.forEach((c) => blocco.append(riga(comandi.get(c.id))));
        return blocco;
    });
    const righe = () => [...elenco.querySelectorAll(".tk-riga")];
    const chi = (una) => una.dataset.comando;
    const tastiIn = (una) => [...una.querySelectorAll("kbd")].map((tasto) => tasto.textContent);
    const erano = new Map(righe().map((una) => [chi(una), tastiIn(una)]));
    const stavano = posti(righe(), chi);
    elenco.replaceChildren(...zone);
    if (!tastiera || !elenco.offsetWidth || !erano.size) return;
    scivola(stavano, righe(), chi, 360);
    saleInFila(righe().filter((una) => !erano.has(chi(una))).slice(0, 24));
    for (const una of righe()) {
        const prima = erano.get(chi(una));
        if (prima) una.querySelectorAll("kbd").forEach((tasto) => {
            if (!prima.includes(tasto.textContent)) muovi(tasto, [{ opacity: 0, scale: ".5" }, {}], 380, 0, MOLLA);
        });
    }
    saleInFila(elenco.querySelectorAll(".tk-domanda, .tk-ascolta"));
}

function ascolta(evento) {
    if (!ascolto || ascolto.domanda) return;
    evento.preventDefault();
    evento.stopImmediatePropagation();
    if (evento.type !== "keydown") return;
    if (evento.key === "Escape") { smettiDiAscoltare(); return; }
    const combo = combinazione(evento);
    if (!combo) return;
    const id = ascolto.id;
    if (tastiDi(id).includes(combo)) { di(`«${aParole(combo)}» c'è già.`); smettiDiAscoltare(); return; }
    prova(id, [...tastiDi(id), combo]);
}

function prova(id, tasti) {
    const voluti = tasti || comandi.get(id).predefiniti;
    for (const combo of voluti) {
        if (tastiDi(id).includes(combo)) continue;
        const altro = chiLoUsa(id, combo);
        if (altro && altro.fisso) {
            di(`«${aParole(combo)}» serve già a «${altro.nome}», che non si cambia.`, true);
            smettiDiAscoltare();
            return;
        }
        if (altro) {
            ascolto = { id, domanda: { combo, altro, tasti } };
            disegna();
            return;
        }
    }
    salva(id, tasti);
}

sceltaZona?.addEventListener("change", () => {
    ascolto = null;
    tastoScelto = "";
    disegna();
});
mostraTutti?.addEventListener("click", () => {
    tastoScelto = "";
    disegna();
});

window.addEventListener("keydown", (evento) => {
    if (!tastiera?.offsetWidth || ascolto || evento.repeat || evento.target.matches("input, textarea, select")) return;
    const premuto = evento.key === " " ? "Space" : evento.key === "Control" ? "Ctrl" : evento.key.length === 1 ? evento.key.toUpperCase() : evento.key;
    const tasto = [...tastiera.querySelectorAll("button")].find((uno) => uno.dataset.tasto === premuto);
    if (tasto) muovi(tasto, [{ scale: "1" }, { scale: ".8", offset: .35 }, { scale: "1" }], 240, 0, "ease-out", "none");
}, true);
window.addEventListener("keydown", ascolta, true);
window.addEventListener("keyup", ascolta, true);

document.querySelector("[data-tasti-tutti-da-capo]")?.addEventListener("click", async () => {
    try {
        const risposta = await manda("/api/tasti", { tutti_da_capo: true });
        cambiati = new Set(risposta.cambiati);
        aggiorna(risposta.tasti);
        di("Tutti i tasti sono tornati quelli di partenza.");
    } catch (errore) {
        di(errore.message, true);
    }
    ascolto = null;
    disegna();
});

disegna();
