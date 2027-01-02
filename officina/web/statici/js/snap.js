import { anima } from "./barra_animata.js";
import { chiedi, mandaModulo, movimentoAcceso, numeroAParole, qualcosaSopraLaPagina, scattiAParole, siStaScrivendo } from "./comune.js";
import { ESCE, MOLLA, muovi, sale, saleInFila, scuoti } from "./moti.js";
import { CHI, FILTRI, Snap } from "./snap_dati.js";
import { Vetro, durata, el, icona } from "./snap_vetro.js";

const uno = (id) => document.getElementById(id);
const pagina = uno("snap");
const corpo = uno("sn-corpo");
const dati = new Snap();
const vetro = new Vetro();
const ATTORNO = 26;
const OGNI = 600;
const A_PEZZI = 12;
let fase = "";
let filtro = "tutti";
let chi = 0;
let vista = "uno";
let ora = null;
let occupato = false;
let barra = null;
let finisceAvviso = 0;
let arrivo = "";
let giorni = [];
let guardiano = null;

const lista = (quale = filtro) => dati.lista(quale, chi);
const corrente = () => dati.per.get(ora);
const tenuti = () => dati.voci.filter((x) => x.scelta === "si").length;

function testa() {
    const scegli = fase === "scelta";
    const quanti = scegli ? tenuti() : 0;
    for (const id of ["sn-chi", "sn-annulla", "sn-aggiungi"]) uno(id).hidden = !scegli;
    uno("sn-tutti").hidden = !scegli || vista !== "uno";
    uno("sn-uno").hidden = !scegli || vista === "uno";
    uno("sn-filtri").hidden = !scegli;
    if (!scegli) return;
    uno("sn-chi").textContent = CHI[chi];
    uno("sn-annulla").disabled = !dati.disfatti.length;
    uno("sn-aggiungi").disabled = !quanti;
    uno("sn-aggiungi").textContent = quanti ? `Aggiungi ${scattiAParole(quanti)}` : "Aggiungi";
    const conti = Object.fromEntries(Object.keys(FILTRI).map((k) => [k, lista(k).length]));
    const voci = Object.keys(FILTRI).filter((k) => k === "tutti" || k === filtro || conti[k]);
    if (!barra || barra.dataset.voci !== voci.join()) {
        barra = el('<div class="ba" role="group" aria-label="Quali snap"></div>');
        barra.dataset.voci = voci.join();
        for (const k of voci) barra.append(el(`<button class="ba-t" type="button" data-sn="filtro" data-k="${k}">${FILTRI[k]}<small></small></button>`));
        uno("sn-filtri").replaceChildren(barra);
        anima(barra);
    }
    for (const voce of barra.querySelectorAll("[data-k]")) {
        voce.setAttribute("aria-pressed", voce.dataset.k === filtro);
        voce.querySelector("small").textContent = numeroAParole(conti[voce.dataset.k]);
    }
}

function dati_(x) {
    const domanda = dati.domanda(x);
    const titolo = { pezzi: "È un video solo?", stesso: "È lo stesso scatto?", scritta: "È la sua scritta?" }[domanda];
    const righe = [titolo ? `${x.giorno}, ${x.ora}` : `Ore ${x.ora}`];
    if (x.tempi.length > 1) righe.push(`${x.tempi.length} pezzi uniti in un video`);
    if (x.mio !== null) righe.push(x.mio ? "Mandato da te" : "Ricevuto");
    const note = [];
    if (x.gia === "sicuro") note.push("Ce l'hai già in LocBox");
    if (x.rovinato) note.push("LocBox non riesce a leggerlo o a salvarlo");
    return el(`<div class="sn-dati"><h2>${titolo || x.giorno}</h2>${righe.map((r) => `<p>${r}</p>`).join("")}${note.map((r) => `<p class="sn-nota">${r}</p>`).join("")}</div>`);
}

const diviso = (dopo, quanti) => (quanti === 2 ? "Dividi in due" : `Dividi dopo il pezzo ${dopo}`);

function tasti(x) {
    const domanda = dati.domanda(x);
    const due = (si, no) => el(`<div class="sn-az"><button class="sn-si" type="button" data-sn="risposta" data-k="si">${icona("si")}${si}</button><button class="sn-no" type="button" data-sn="risposta" data-k="no">${icona("no")}${no}</button></div>`);
    if (domanda === "pezzi") return due("Sì, uniscili", "No, sono due");
    if (domanda === "stesso") return due("Sì, ce l'ho già", "No, è un altro");
    if (domanda === "scritta") return due("Sì, è la sua", "No, toglila");
    if (x.gia === "sicuro" && x.scelta !== "si") return el('<div class="sn-az"><button class="sn-pic" type="button" data-sn="si">Aggiungilo lo stesso</button></div>');
    const scritta = x.scritte.length ? `<button class="sn-pic" type="button" data-sn="scritta">${x.scritta ? "Togli la scritta" : "Rimetti la scritta"}</button>` : "";
    const libero = x.video && !x.rovinato && x.gia !== "sicuro";
    const dividi = libero && x.tempi.length > 1 ? `<button class="sn-pic" type="button" data-sn="dividi">${diviso(1, x.tempi.length)}</button>` : "";
    const unisci = libero && dati.prossimo(x) ? '<button class="sn-pic" type="button" data-sn="unisci">Unisci al prossimo</button>' : "";
    return el(`<div class="sn-az"><button class="sn-si" type="button" data-sn="si" aria-pressed="${x.scelta === "si"}" aria-keyshortcuts="ArrowUp">${icona("si")}${x.scelta === "si" ? "Tenuto" : "Lo tengo"}</button><button class="sn-no" type="button" data-sn="no" aria-pressed="${x.scelta === "no"}" aria-keyshortcuts="ArrowDown">${icona("no")}${x.scelta === "no" ? "Scartato" : "Questo no"}</button>${scritta}${dividi}${unisci}</div>`);
}

function vuoto() {
    const controllare = filtro === "tutti" ? lista("dubbi").length : 0;
    const quanti = tenuti();
    const finito = filtro === "tutti" || filtro === "dubbi";
    const detto = controllare ? `Restano ${numeroAParole(controllare)} da controllare: LocBox non è sicuro.`
        : quanti ? `${scattiAParole(quanti)} ${quanti === 1 ? "pronto" : "pronti"} da aggiungere.` : "Non ne hai tenuto nessuno.";
    const torna = controllare ? ["dubbi", "Controllali"] : filtro !== "tutti" && lista("tutti").length ? ["tutti", "Torna a scegliere"] : null;
    mostra(el(`<div class="sn-vuoto"><h2>${finito ? "Qui hai finito" : "Qui non c'è niente"}</h2><p>${detto}</p>${torna ? `<div class="sn-riga"><button class="tasto-linea" type="button" data-sn="filtro" data-k="${torna[0]}">${torna[1]}</button></div>` : ""}</div>`));
}

function mostra(cosa) {
    vetro.ferma();
    guardiano?.disconnect();
    corpo.replaceChildren(cosa);
    saleInFila(cosa.children);
}

function striscia(piano) {
    const fila = corpo.querySelector(".sn-fila");
    if (!fila) return;
    const tutti = lista();
    const posto = tutti.findIndex((x) => x.id === ora);
    const vicini = tutti.slice(Math.max(0, posto - ATTORNO), posto + ATTORNO + 1);
    const vecchi = new Map([...fila.children].map((x) => [x.dataset.k, x]));
    const era = vecchi.get(String(ora))?.getBoundingClientRect().left;
    fila.replaceChildren(...vicini.map((x) => {
        const pezzo = vecchi.get(String(x.id)) || el(`<button class="sn-t" type="button" data-sn="vai" data-k="${x.id}" style="width:${Math.round(62 * vetro.forma(x))}px" tabindex="-1" aria-label="${x.giorno}, ${x.ora}"><img src="/snap/${x.id}/anteprima" alt="" decoding="async"></button>`);
        pezzo.classList.toggle("si", x.scelta === "si");
        pezzo.classList.toggle("no", x.scelta === "no");
        pezzo.toggleAttribute("aria-current", x.id === ora);
        return pezzo;
    }));
    const mio = fila.querySelector("[aria-current]");
    if (!mio) return;
    fila.getAnimations().forEach((a) => a.cancel());
    fila.style.transform = `translateX(${-(mio.offsetLeft + mio.offsetWidth / 2)}px)`;
    const adesso = mio.getBoundingClientRect().left;
    if (piano && era !== undefined && Math.abs(era - adesso) > 1) {
        fila.animate([{ translate: `${era - adesso}px` }, { translate: "0px" }], { duration: movimentoAcceso() ? 320 : 0, easing: ESCE });
    }
}

function guarda(come = 0) {
    const tutti = lista();
    if (!tutti.some((x) => x.id === ora)) ora = tutti[0]?.id ?? null;
    const x = corrente();
    if (!x) {
        vuoto();
        return;
    }
    let riquadro = corpo.querySelector(".sn-uno");
    if (!riquadro) {
        guardiano?.disconnect();
        corpo.replaceChildren(el('<div class="sn-uno"></div>'), el('<div class="sn-str"><div class="sn-fila"></div></div>'));
        riquadro = corpo.querySelector(".sn-uno");
    }
    const scena = vetro.scena(x, dati.domanda(x), corpo);
    riquadro.replaceChildren(dati_(x), scena, tasti(x));
    vetro.parti();
    striscia(Boolean(come));
    const posto = tutti.indexOf(x);
    vetro.prepara([tutti[posto + 1], tutti[posto + 2], tutti[posto - 1]]);
    if (come === "entra") muovi(scena, [{ opacity: 0, transform: "translateY(40px) scale(.94)" }, {}], 480, 60, MOLLA);
    else if (come) muovi(scena, [{ opacity: 0, transform: `translateX(${come * 70}px) scale(.97)` }, {}], 320);
    if (come) muovi(riquadro.firstChild, [{ opacity: 0, transform: `translateX(${(come === "entra" ? -1 : come) * 16}px)` }, {}], 280, 40);
}

function mattonella(x) {
    return `<button class="sn-q ${x.scelta || ""}" type="button" data-sn="tocca" data-k="${x.id}" style="width:${Math.round(190 * vetro.forma(x))}px" aria-pressed="${x.scelta === "si"}" aria-label="${x.giorno}, ${x.ora}"><img src="/snap/${x.id}/anteprima" alt="" loading="lazy" decoding="async">${x.video ? `<span>${durata(x.durata)}</span>` : ""}</button>`;
}

function altriGiorni(entra) {
    const dove = corpo.querySelector(".sn-tutti");
    const nuovi = giorni.splice(0, A_PEZZI).map(([giorno, suoi]) => el(`<section class="sn-g"><header><h2>${giorno}<small>${numeroAParole(suoi.length)} snap</small></h2><button class="sn-chi" type="button" data-sn="giorno" data-k="${suoi[0].id}" data-scelta="si">Tienili tutti</button><button class="sn-chi" type="button" data-sn="giorno" data-k="${suoi[0].id}" data-scelta="no">Nessuno</button></header><div class="sn-gr">${suoi.map(mattonella).join("")}</div></section>`));
    dove.lastChild.before(...nuovi);
    if (entra) [...dove.querySelectorAll(".sn-q")].slice(0, 24).forEach((x, k) => muovi(x, [{ opacity: 0, transform: "scale(.9)" }, {}], 320, k * 18));
}

function insieme(entra) {
    const tutti = lista();
    const scorso = corpo.querySelector(".sn-tutti")?.scrollTop || 0;
    if (!tutti.length) {
        vuoto();
        return;
    }
    vetro.ferma();
    guardiano?.disconnect();
    giorni = [...Map.groupBy(tutti, (x) => x.giorno)];
    corpo.replaceChildren(el('<div class="sn-tutti"><i class="sn-fondo"></i></div>'));
    const dove = corpo.firstChild;
    altriGiorni(entra);
    while (giorni.length && dove.scrollHeight < scorso + dove.clientHeight * 2) altriGiorni(false);
    dove.scrollTop = scorso;
    guardiano = new IntersectionObserver((viste) => {
        if (!viste.some((v) => v.isIntersecting) || !giorni.length) return;
        altriGiorni(false);
        guardiano.unobserve(dove.lastChild);
        guardiano.observe(dove.lastChild);
    }, { root: dove, rootMargin: "1200px" });
    guardiano.observe(dove.lastChild);
}

function disegna(come) {
    testa();
    if (vista === "uno") guarda(come);
    else insieme(come === "entra");
}

function avvisa(testo, conAnnulla = true) {
    const avviso = uno("sn-dice");
    avviso.firstElementChild.textContent = testo;
    avviso.lastElementChild.hidden = !conAnnulla;
    avviso.hidden = false;
    muovi(avviso, [{ opacity: 0, transform: "translate(-50%, 14px)" }, { opacity: 1, transform: "translate(-50%, 0)" }]);
    clearTimeout(finisceAvviso);
    finisceAvviso = setTimeout(() => { avviso.hidden = true; }, 5000);
}

const zitto = () => { uno("sn-dice").hidden = true; };

function decidi(scelta) {
    const x = corrente();
    if (!x || occupato || dati.domanda(x) || (x.gia === "sicuro" && scelta === "no" && x.scelta !== "si")) return;
    zitto();
    const tutti = lista();
    const posto = tutti.indexOf(x);
    const prossimo = tutti[posto + 1] || tutti[posto - 1];
    dati.fai([{ id: x.id, scelta: x.scelta === scelta ? null : scelta }]);
    if (dati.va(x, filtro)) {
        disegna(0);
        return;
    }
    const scena = corpo.querySelector(".sn-uno")?.children[1];
    const avanti = () => {
        ora = prossimo?.id ?? null;
        occupato = false;
        disegna(1);
    };
    if (!scena || !movimentoAcceso()) {
        avanti();
        return;
    }
    occupato = true;
    vetro.ferma();
    scena.animate([{}, { opacity: 0, transform: scelta === "si" ? "translateY(-46%) scale(.8)" : "translateY(40%) scale(.86)" }], { duration: 200, easing: "cubic-bezier(.4, 0, .9, .5)", fill: "forwards" }).finished.then(avanti, avanti);
}

function vai(passo) {
    if (occupato) return;
    const tutti = lista();
    const dopo = tutti[tutti.findIndex((x) => x.id === ora) + passo];
    if (!dopo) return;
    ora = dopo.id;
    guarda(Math.sign(passo));
}

function rispondi(si) {
    const x = corrente();
    const domanda = x && dati.domanda(x);
    if (!domanda || occupato) return;
    const tutti = lista();
    const posto = tutti.indexOf(x);
    const prossimo = tutti[posto + 1] || tutti[posto - 1];
    if (domanda === "pezzi") dati.fai([], [{ prima: x.coppia.prima, dopo: x.coppia.dopo, risposta: si ? "si" : "no" }], x.id);
    else if (domanda === "stesso") dati.fai([{ id: x.id, gia: si ? "sicuro" : "no" }]);
    else dati.fai([{ id: x.id, scritta_dubbia: false, scritta: si }]);
    if (!dati.va(x, filtro)) ora = prossimo?.id ?? null;
    disegna(1);
    avvisa({ pezzi: si ? "Uniti in un video solo." : "Restano due video.", stesso: si ? "Segnato: ce l'hai già." : "È tra quelli da scegliere.", scritta: si ? "La scritta resta." : "Scritta tolta." }[domanda]);
}

async function ricuci(fai, detto) {
    const x = corrente();
    if (!x || occupato) return;
    zitto();
    occupato = true;
    let bene = true;
    const guaio = dati.guaio;
    dati.guaio = (errore) => {
        bene = false;
        return guaio(errore);
    };
    try {
        await fai(x);
        await dati.fila;
    } catch (errore) { await dati.guaio(errore); }
    dati.guaio = guaio;
    occupato = false;
    if (!bene) return;
    ora = x.id;
    disegna(0);
    avvisa(detto);
}

async function annulla() {
    if (occupato) return;
    zitto();
    const quale = dati.annulla();
    if (quale === null) return;
    occupato = true;
    await dati.fila;
    occupato = false;
    const x = dati.per.get(quale);
    if (x?.parti && !dati.va(x, filtro)) filtro = Object.keys(FILTRI).find((k) => dati.va(x, k)) || "tutti";
    ora = quale;
    disegna(0);
}

const FAI = {
    filtro: (b) => { zitto(); filtro = b.dataset.k; ora = null; disegna(1); },
    chi: () => { zitto(); chi = (chi + 1) % 3; disegna(0); },
    vista: () => { zitto(); vista = vista === "uno" ? "tutti" : "uno"; corpo.replaceChildren(); disegna("entra"); },
    annulla,
    si: () => decidi("si"),
    no: () => decidi("no"),
    risposta: (b) => rispondi(b.dataset.k === "si"),
    vai: (b) => vai(lista().findIndex((x) => x.id === Number(b.dataset.k)) - lista().findIndex((x) => x.id === ora)),
    scritta: (b) => {
        const x = corrente();
        dati.fai([{ id: x.id, scritta: !x.scritta }]);
        vetro.scritta(x.scritta);
        b.textContent = x.scritta ? "Togli la scritta" : "Rimetti la scritta";
        testa();
    },
    dividi: () => ricuci((x) => dati.taglia(x, vetro.taglio), "Ora sono due video."),
    unisci: () => ricuci((x) => dati.fai([], [{ prima: x.parti.at(-1).id, dopo: dati.prossimo(x).id, risposta: "si" }], x.id), "Uniti in un video solo."),
    gioca: () => vetro.gioca(),
    suono: () => vetro.suono(),
    salta: (b, evento) => vetro.salta(b, evento),
    tocca: (b) => {
        const x = dati.per.get(Number(b.dataset.k));
        if (dati.domanda(x)) {
            vista = "uno";
            ora = x.id;
            corpo.replaceChildren();
            disegna("entra");
            return;
        }
        dati.fai([{ id: x.id, scelta: x.scelta === "si" ? null : "si" }]);
        b.className = `sn-q ${x.scelta || ""}`;
        b.setAttribute("aria-pressed", x.scelta === "si");
        muovi(b, [{ transform: "scale(.95)" }, {}], 280, 0, MOLLA);
        testa();
    },
    giorno: (b) => {
        const giorno = dati.per.get(Number(b.dataset.k)).giorno;
        const suoi = lista().filter((x) => x.giorno === giorno && !dati.domanda(x));
        if (!suoi.length) return;
        dati.fai(suoi.map((x) => ({ id: x.id, scelta: b.dataset.scelta })));
        disegna(0);
        const uno_ = suoi.length === 1;
        avvisa(`${scattiAParole(suoi.length)} ${b.dataset.scelta === "si" ? (uno_ ? "tenuto" : "tenuti") : (uno_ ? "scartato" : "scartati")}`);
    },
    chiedi: () => aprire(uno("sn-dove").hidden),
    ancora: () => entra(),
    riprendi: async () => {
        try {
            await mandaPrepara();
            segui();
        } catch (errore) { inciampo(errore.message); }
    },
    ferma: async () => { await chiedi("/api/snap/ferma", { method: "POST" }).catch(() => {}); segui(); },
};

const mandaPrepara = () => fetch("/snap/prepara", { method: "POST", headers: { Accept: "application/json" }, body: new URLSearchParams(), redirect: "manual" }).then(async (r) => {
    if (r.type !== "opaqueredirect" && !r.ok) throw new Error((await r.json().catch(() => ({}))).messaggio || "Non ci sono riuscito.");
});

function aprire(si) {
    const dove = uno("sn-dove");
    dove.hidden = !si;
    uno("sn-aggiungi").setAttribute("aria-expanded", si);
    if (!si) return;
    uno("sn-dove-male").hidden = true;
    uno("sn-arrivo").value = arrivo;
    dove.querySelector("[type=submit]").textContent = `Aggiungi ${scattiAParole(tenuti())}`;
    muovi(dove, [{ opacity: 0, transform: "translateY(-8px) scale(.97)" }, {}], 220);
    dove.querySelector("[type=submit]").focus({ preventScroll: true });
}

uno("sn-dove").addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const male = uno("sn-dove-male");
    const tasto = evento.target.querySelector("[type=submit]");
    tasto.disabled = true;
    try {
        await dati.fila;
        const scritto = uno("sn-arrivo").value.trim();
        if (scritto !== arrivo) await mandaModulo("/api/snap/arrivo", { percorso: scritto });
        await chiedi("/api/snap/importa", { method: "POST" });
        aprire(false);
        segui();
    } catch (errore) {
        male.textContent = errore.message;
        male.hidden = false;
        scuoti(evento.target);
    }
    tasto.disabled = false;
});

function inciampo(testo, riprova = true) {
    fase = "male";
    testa();
    mostra(el(`<div class="sn-vuoto"><h2>Non ci sono riuscito</h2><p></p><div class="sn-riga"><a class="tasto-linea" href="/importazione">Scegli un'altra cartella</a>${riprova ? '<button class="tasto-comando principale" type="button" data-sn="riprendi">Riprova</button>' : ""}</div></div>`));
    corpo.querySelector("p").textContent = testo;
}

function avanza(come) {
    if (fase !== "lavora") {
        fase = "lavora";
        testa();
        mostra(el(`<div class="sn-vuoto">${come.cosa_fa === "importa" ? "" : "<h2>Sono gli snap di Snapchat</h2>"}<div class="sn-grosso">0%</div><p></p><span class="sn-bar"><i></i></span><div class="sn-riga"><button class="tasto-linea" type="button" data-sn="ferma">Fermati</button></div></div>`));
    }
    const quanto = come.percento || 0;
    corpo.querySelector(".sn-grosso").textContent = `${quanto}%`;
    corpo.querySelector("p").textContent = come.passo || "";
    corpo.querySelector(".sn-bar i").style.transform = `scaleX(${quanto / 100})`;
}

function finita(come) {
    fase = "fatto";
    testa();
    const resto = lista("tutti").length + lista("dubbi").length;
    const tornati = come.tornati ? `<p>${come.tornati === 1 ? "1 non si è salvato" : `${numeroAParole(come.tornati)} non si sono salvati`}: ${come.tornati === 1 ? "lo" : "li"} ritrovi fra quelli da scegliere o da controllare.</p>` : "";
    mostra(el(`<div class="sn-vuoto"><h2>${scattiAParole(come.ultimi)} ${come.ultimi === 1 ? "tenuto" : "tenuti"}</h2><p>LocBox li sta aggiungendo alla Galleria, nel gruppo Snapchat.</p>${tornati}<div class="sn-riga">${resto ? `<button class="tasto-linea" type="button" data-sn="ancora">Continua con gli altri ${numeroAParole(resto)}</button>` : ""}<a class="tasto-comando principale" href="/importazione">Guarda a che punto è</a></div></div>`));
}

async function entra() {
    await dati.leggi();
    fase = "scelta";
    if (!lista(filtro).length) filtro = lista("tutti").length || !lista("dubbi").length ? "tutti" : "dubbi";
    disegna("entra");
}

async function segui() {
    let come;
    let lavorava = "";
    for (;;) {
        try {
            come = await chiedi("/api/snap");
        } catch (errore) {
            inciampo(errore.message);
            return;
        }
        arrivo = come.arrivo;
        if (!come.sta_lavorando) break;
        lavorava = come.cosa_fa;
        avanza(come);
        await new Promise((fine) => { setTimeout(fine, OGNI); });
    }
    if (come.guasto && (lavorava || come.stato !== "scelta")) {
        if (come.stato === "scelta") {
            await entra();
            avvisa(come.guasto, false);
        } else inciampo(come.guasto);
    } else if (come.stato === "scelta") {
        if (lavorava === "importa" && come.finito && (come.ultimi || come.tornati)) {
            await dati.leggi();
            finita(come);
        } else await entra();
    } else if (come.stato === "prepara") {
        fase = "ferma";
        testa();
        mostra(el('<div class="sn-vuoto"><h2>La preparazione si era fermata</h2><p>I tuoi file non sono stati toccati.</p><div class="sn-riga"><button class="tasto-comando principale" type="button" data-sn="riprendi">Riprendi</button></div></div>'));
    } else {
        fase = "niente";
        testa();
        mostra(el('<div class="sn-vuoto"><h2>Nessuno snap da scegliere</h2><p>In Aggiungi scatti scegli la cartella con gli zip di Snapchat: LocBox li riconosce da solo.</p><div class="sn-riga"><a class="tasto-comando principale" href="/importazione">Vai ad Aggiungi scatti</a></div></div>'));
    }
}

vetro.alTaglio = (dopo, quanti) => {
    const tasto = corpo.querySelector("[data-sn=dividi]");
    if (tasto) tasto.textContent = diviso(dopo, quanti);
};

dati.guaio = async (errore) => {
    dati.disfatti = [];
    await dati.leggi().catch(() => {});
    if (fase === "scelta") disegna(0);
    avvisa(errore.message, false);
};

pagina.addEventListener("click", (evento) => {
    const tasto = evento.target.closest("[data-sn]");
    if (tasto) FAI[tasto.dataset.sn](tasto, evento);
});
pagina.addEventListener("wheel", (evento) => {
    if (!evento.target.closest(".sn-str") || Math.abs(evento.deltaY + evento.deltaX) < 2) return;
    vai(Math.sign(evento.deltaY + evento.deltaX));
}, { passive: true });
document.addEventListener("pointerdown", (evento) => {
    if (!uno("sn-dove").hidden && !evento.target.closest("#sn-dove, #sn-aggiungi")) aprire(false);
});
addEventListener("resize", () => { if (fase === "scelta" && vista === "uno") guarda(0); });
document.addEventListener("keydown", (evento) => {
    const tasto = evento.key;
    if (tasto === "Escape" && !uno("sn-dove").hidden) {
        evento.preventDefault();
        aprire(false);
        uno("sn-aggiungi").focus();
        return;
    }
    if (fase !== "scelta" || qualcosaSopraLaPagina() || siStaScrivendo(evento.target) || !uno("sn-dove").hidden) return;
    if ((evento.ctrlKey || evento.metaKey) && tasto.toLowerCase() === "z") {
        evento.preventDefault();
        evento.stopImmediatePropagation();
        annulla();
        return;
    }
    if (evento.ctrlKey || evento.metaKey || evento.altKey || vista !== "uno") return;
    const cosa = { ArrowRight: () => vai(1), ArrowLeft: () => vai(-1), ArrowUp: () => decidi("si"), ArrowDown: () => decidi("no") }[tasto]
        || (tasto === " " && !evento.target.closest("button, a") ? () => vetro.gioca() : null);
    if (!cosa) return;
    evento.preventDefault();
    evento.stopImmediatePropagation();
    cosa();
}, true);

segui();
