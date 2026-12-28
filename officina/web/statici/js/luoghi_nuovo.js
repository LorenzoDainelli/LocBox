import { chiedi, comeSiScorre, mandaModulo, numeroAParole, scattiAParole, siStaScrivendo } from "/statici/js/comune.js";
import { $, avvisa, comeTornato, crea, indiceDeiLuoghi, nomeCompleto } from "/statici/js/luoghi_comune.js";
import { creaMappa, fermo } from "/statici/js/mappa_viva.js";

const MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
    "agosto", "settembre", "ottobre", "novembre", "dicembre"];
const DA_VICINO = 15000;
const MOLLA = "cubic-bezier(.34, 1.45, .5, 1)";
const ESCE = "cubic-bezier(.2, .8, .2, 1)";
const RIPOSO = 2600;

const pagina = document.querySelector(".lv-pagina");
const casa = $("lv-mappa");
const striscia = $("lv-striscia");
const viaggio = $("lv-viaggio");
const domanda = $("lv-domanda");
const nota = $("lv-nota");
const finestra = $("lv-finestra");
const menu = $("lv-menu");
const tempo = $("lv-tempo");
const schede = $("lv-schede");

let dati = { mesi: [], luoghi: [], tappe: [], gruppi: [], fermi: [] };
let perId = new Map();
let scheda = "viaggi";
let tappa = 0;
let quale = 0;
let mira = null;
let periodo = null;
let mesi = [];
let ronda = 0;
let corsa = 0;
let rotta = null;
let tratto = null;
let entrata = true;
let richiesta = 0;

const muovi = (cosa, quadri, durata, attesa = 0, come = ESCE) => (cosa && !fermo()
    ? cosa.animate(quadri, { duration: durata, delay: attesa, easing: come, fill: "backwards" }) : null);
const miniatura = (foto) => (foto ? `/miniatura/${Number(foto[1])}` : "");
const gradi = (lat, lon) => `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
const segno = (quale_) => $(quale_).content.cloneNode(true);
const luogoDi = (t) => perId.get(t?.luogo);
const daMettere = () => [...dati.fermi.map((l) => ({ chiave: `f${l.id}`, luogo: l })), ...dati.gruppi.map((g) => ({ chiave: `g${g.primo}`, gruppo: g }))];

const mappa = creaMappa(casa, {
    operaio: pagina.dataset.operaio, largo: pagina.dataset.largo, vicino: pagina.dataset.vicino,
    vuoto: cliccatoIlVuoto, zona: sceltaLaZona,
});
casa.addEventListener("mappa-guasta", () => stato("Non trovo i contorni del mondo: i luoghi si vedono lo stesso."));

function stato(testo) {
    $("lv-stato").textContent = testo;
    $("lv-stato").hidden = !testo;
}

function giorno(testo) {
    const [anno, mese, numero] = testo.split("-").map(Number);
    return { anno, mese: MESI[mese - 1], numero };
}

function quando(dal, al) {
    if (!dal) return "Senza data";
    const a = giorno(dal), b = giorno(al);
    if (dal === al) return `${a.numero} ${a.mese} ${a.anno}`;
    if (a.anno === b.anno && a.mese === b.mese) return `${a.numero}–${b.numero} ${a.mese} ${a.anno}`;
    return `${a.numero} ${a.mese}${a.anno === b.anno ? "" : ` ${a.anno}`} – ${b.numero} ${b.mese} ${b.anno}`;
}

function anni(dal, al) {
    if (!dal) return "";
    return dal.slice(0, 4) === al.slice(0, 4) ? dal.slice(0, 4) : `${dal.slice(0, 4)}–${al.slice(0, 4)}`;
}

function giorniDelPeriodo() {
    if (!periodo) return { dal: "", al: "" };
    const [anno, mese] = periodo[1].split("-").map(Number);
    return { dal: `${periodo[0]}-01`, al: `${periodo[1]}-${String(new Date(anno, mese, 0).getDate()).padStart(2, "0")}` };
}

function inGalleria(parti) {
    const { dal, al } = giorniDelPeriodo();
    const tutto = { ...(dal ? { dal, al } : {}), ...parti };
    return `/?${new URLSearchParams(tutto)}`;
}

function fotoDi(foto, luogo, k = null) {
    const via = crea("a", "lv-foto");
    via.href = `/scatto/${Number(foto[0])}${luogo ? `?luogo=${Number(luogo)}` : ""}`;
    via.setAttribute("aria-label", "Apri lo scatto");
    via.style.setProperty("--ar", foto[2]);
    if (k !== null) via.style.setProperty("--k", k);
    const immagine = crea("img");
    immagine.src = miniatura(foto);
    immagine.alt = "";
    immagine.decoding = "async";
    immagine.draggable = false;
    via.append(immagine);
    return via;
}

async function carica(piano = true) {
    const questa = ++richiesta;
    const { dal, al } = giorniDelPeriodo();
    const aperta = dati.tappe[tappa];
    const inCoda = daMettere()[quale]?.chiave;
    let arrivati;
    try {
        arrivati = await chiedi(`/api/luoghi/viaggi?${new URLSearchParams({ dal, al })}`);
    } catch (errore) {
        stato(errore.message || "Non riesco a leggere i luoghi. Riprova fra poco.");
        return;
    }
    if (questa !== richiesta) return;
    dati = arrivati;
    perId = new Map(dati.luoghi.map((voce) => [voce.id, voce]));
    if (aperta && piano) {
        const stessa = dati.tappe.findIndex((t) => t.luogo === aperta.luogo && t.dal <= aperta.al && t.al >= aperta.dal);
        tappa = stessa >= 0 ? stessa : Math.min(tappa, dati.tappe.length - 1);
    } else tappa = 0;
    tappa = Math.max(0, tappa);
    const coda = daMettere();
    const ancora = coda.findIndex((voce) => voce.chiave === inCoda);
    quale = ancora >= 0 ? ancora : Math.max(0, Math.min(quale, coda.length - 1));
    disegnaIMesi();
    mostra(true);
}

function mostra(stessa = false) {
    const coda = daMettere();
    pagina.dataset.scheda = scheda;
    for (const voce of schede.querySelectorAll("[data-scheda]")) voce.setAttribute("aria-selected", String(voce.dataset.scheda === scheda));
    $("lv-quanti").textContent = numeroAParole(coda.length);
    $("lv-quanti").hidden = !coda.length;
    const inElenco = scheda === "elenco";
    casa.hidden = inElenco;
    $("lv-elenco").hidden = !inElenco;
    const inViaggio = scheda === "viaggi" && !mira;
    if (!inViaggio) fermaLaRonda();
    viaggio.hidden = !inViaggio;
    striscia.hidden = !inViaggio || !dati.tappe.length;
    $("lv-comandi").hidden = !inViaggio || !dati.tappe.length;
    domanda.hidden = scheda !== "mettere" || Boolean(mira);
    nota.hidden = !mira;
    casa.classList.toggle("mv-mira", Boolean(mira) || scheda === "mettere" && Boolean(coda[quale]?.luogo));
    if (mira) nota.querySelector("b").textContent = mira.nome;
    if (inElenco) return;
    stato("");
    if (inViaggio) mostraIViaggi(stessa);
    else mostraDaMettere(coda, stessa);
}

function spilliDelViaggio() {
    const aperta = dati.tappe[tappa];
    const inArrivo = tratto !== null;
    return dati.luoghi.filter((l) => l.scatti || l.id === aperta?.luogo).map((l) => {
        const su = l.id === aperta?.luogo && !inArrivo;
        return {
            chiave: `v${l.id}`, id: l.id, lat: l.lat, lon: l.lon, nome: l.nome, su, piccolo: !su,
            scatti: su ? aperta.scatti : l.scatti, foto: su ? miniatura(aperta.foto[0]) : "",
        };
    });
}

function spilliDiTutti() {
    const accesa = daMettere()[quale]?.chiave;
    return [
        ...dati.luoghi.filter((l) => l.scatti).map((l) => ({
            chiave: `l${l.id}`, id: l.id, lat: l.lat, lon: l.lon, nome: l.nome, scatti: l.scatti,
            foto: l.copertina ? `/miniatura/${Number(l.copertina)}` : "",
        })),
        ...dati.gruppi.map((g) => ({
            chiave: `g${g.primo}`, primo: g.primo, lat: g.lat, lon: g.lon, nome: "", scatti: g.scatti,
            foto: miniatura(g.foto[0]), ignoto: true, su: `g${g.primo}` === accesa && !mira,
        })),
    ];
}

const tuttiIPunti = () => [...dati.luoghi.filter((l) => l.scatti), ...(scheda === "mettere" ? dati.gruppi : [])].map((v) => [v.lat, v.lon]);

function lettere(titolo, verso = 1) {
    if (!titolo || fermo() || titolo.textContent.length > 26) return;
    const testo = titolo.textContent;
    titolo.setAttribute("aria-label", testo);
    titolo.textContent = "";
    let ultima = null;
    [...testo].forEach((lettera, k) => {
        const una = crea("span", "lv-lettera", lettera);
        titolo.append(una);
        ultima = muovi(una, [{ opacity: 0, transform: `translate(${verso * 14}px, 34px) rotate(${verso * 9}deg)` }, {}], 460, k * 24, MOLLA);
    });
    ultima?.finished.then(() => { if (titolo.isConnected) titolo.textContent = testo; }).catch(() => null);
}

function schedaDelViaggio(verso) {
    const t = dati.tappe[tappa], l = luogoDi(t);
    const vecchio = viaggio.querySelector(".lv-ventaglio");
    if (vecchio && verso && !fermo()) {
        const via = crea("div", "lv-ventaglio lv-via");
        via.append(...vecchio.children);
        via.style.top = `${vecchio.offsetTop}px`;
        viaggio.parentElement.querySelectorAll(".lv-via").forEach((v) => v.remove());
        casa.append(via);
        const uscite = [...via.children].map((f, k, tutte) => f.animate(
            [{}, { transform: `translate(${-verso * 190}px, ${40 - k * 8}px) rotate(${-verso * 22}deg) scale(.8)`, opacity: 0 }],
            { duration: 300, delay: (tutte.length - 1 - k) * 22, easing: "cubic-bezier(.5, 0, .8, .4)", fill: "both" }));
        Promise.allSettled(uscite.map((u) => u.finished)).then(() => via.remove());
    }
    if (!t || !l) {
        const vuoto = dati.fermi.length || dati.gruppi.length
            ? "I viaggi compaiono quando i luoghi hanno un punto sulla mappa: comincia da «Da mettere»."
            : "Un luogo è come un album: «Casa al mare», «Montagna», «Dai nonni».";
        viaggio.replaceChildren(crea("h2", "", "Nessun viaggio"), crea("p", "", periodo ? "In questo periodo non c'è nessuno scatto con un luogo." : vuoto));
        return;
    }
    const nome = crea("h2"), via = crea("a", "", l.nome);
    via.href = inGalleria({ luogo: l.id, dal: t.dal, al: t.al });
    nome.append(via);
    if (l.nome.length > 14) nome.classList.add("lungo");
    const riga = crea("div", "lv-azioni");
    const punto = crea("button", "lv-punto");
    punto.type = "button";
    punto.dataset.fai = "punto";
    punto.setAttribute("aria-label", `Cambia il punto di ${l.nome}`);
    punto.append(segno("lv-segno-punto"), crea("span", "numeri", gradi(l.lat, l.lon)));
    const altro = crea("button", "al-ic");
    altro.type = "button";
    altro.dataset.fai = "menu";
    altro.setAttribute("aria-label", "Cambia questo luogo");
    altro.setAttribute("aria-haspopup", "menu");
    altro.append(segno("lv-segno-altro"));
    riga.append(punto, altro);
    const ventaglio = crea("div", "lv-ventaglio");
    ventaglio.append(...[...t.foto].reverse().map((f, k) => fotoDi(f, l.id, k)));
    viaggio.replaceChildren(crea("p", "", quando(t.dal, t.al)), nome,
        crea("p", "", [scattiAParole(t.scatti), ...(t.dentro.length ? [t.dentro.join(", ")] : [])].join(" · ")), riga, ventaglio);
    if (verso === null) return;
    [...viaggio.children].forEach((cosa, k) => {
        if (!cosa.matches("h2, .lv-ventaglio")) muovi(cosa, [{ opacity: 0, transform: `translateX(${(verso || -1) * 26}px)` }, {}], 280, k * 40);
    });
    lettere(via, verso || 1);
    [...ventaglio.children].forEach((f, k) => muovi(f, [{ opacity: 0, transform: "translate(0, 70px) rotate(-16deg) scale(.7)" }, {}], 560, 90 + k * 60, MOLLA));
}

function riempiLaStriscia() {
    let anno = "";
    striscia.replaceChildren(...dati.tappe.flatMap((t, k) => {
        const pezzi = [];
        if (t.dal.slice(0, 4) !== anno) {
            anno = t.dal.slice(0, 4);
            pezzi.push(crea("span", "lv-anno numeri", anno));
        }
        const tasto = crea("button", "lv-tappa");
        tasto.type = "button";
        tasto.dataset.tappa = String(k);
        const foto = crea("img");
        foto.loading = "lazy";
        foto.decoding = "async";
        foto.alt = "";
        foto.src = miniatura(t.foto[0]);
        tasto.append(foto, crea("b", "", luogoDi(t)?.nome || ""));
        tasto.setAttribute("aria-label", `${luogoDi(t)?.nome || ""}, ${quando(t.dal, t.al)}`);
        pezzi.push(tasto);
        return pezzi;
    }));
    misureDelMolo = null;
}

function segnaLaTappa(piano) {
    const prima = striscia.querySelector("[aria-current]");
    prima?.removeAttribute("aria-current");
    const adesso = striscia.querySelector(`[data-tappa="${tappa}"]`);
    adesso?.setAttribute("aria-current", "true");
    if (adesso) striscia.scrollTo({ left: adesso.offsetLeft + adesso.offsetWidth / 2 - striscia.clientWidth / 2, behavior: piano ? comeSiScorre() : "auto" });
    $("lv-dove").textContent = `${numeroAParole(tappa + 1)} di ${numeroAParole(dati.tappe.length)}`;
}

const MARGINI = [20, 60, 170, 430];

function mostraIViaggi(stessa) {
    riempiLaStriscia();
    segnaLaTappa(false);
    schedaDelViaggio(stessa && !entrata ? null : 0);
    mappa.mostra(spilliDelViaggio(), MARGINI, disegnaIlTragitto);
    const l = luogoDi(dati.tappe[tappa]);
    if (!l) {
        mappa.inquadra(tuttiIPunti(), entrata ? 0 : 700);
    } else if (entrata) {
        mappa.poni(l.lat - 3.5, l.lon - 7, 3600);
        mappa.vola(l.lat, l.lon, DA_VICINO, 1300);
        entraLaStriscia();
    } else mappa.vola(l.lat, l.lon, Math.max(DA_VICINO, stessa ? mappa.quanto() : 0), 700);
    if (dati.luoghi.length || dati.tappe.length) entrata = false;
}

function entraLaStriscia() {
    const da = striscia.scrollLeft, a = da + striscia.clientWidth;
    [...striscia.children].filter((x) => x.offsetLeft + x.offsetWidth > da && x.offsetLeft < a)
        .forEach((x, k) => muovi(x, [{ opacity: 0, transform: "translate(60px, 44px) rotate(7deg) scale(.8)" }, {}], 520, 140 + k * 42, MOLLA));
    muovi($("lv-comandi"), [{ opacity: 0, transform: "translateY(26px)" }, {}], 420, 320);
    casa.querySelectorAll(".lv-zoom button").forEach((x, k) => muovi(x, [{ opacity: 0, transform: "translateX(24px)" }, {}], 360, 220 + k * 50));
}

function vaiAllaTappa(k) {
    if (!dati.tappe[k] || k === tappa) return;
    const verso = k > tappa ? 1 : -1, da = luogoDi(dati.tappe[tappa]);
    tappa = k;
    const t = dati.tappe[k], l = luogoDi(t);
    segnaLaTappa(true);
    schedaDelViaggio(verso);
    const durata = da?.id === l.id ? 300 : 1050;
    mappa.vola(l.lat, l.lon, DA_VICINO, durata);
    partiPer(da, l, t, durata);
}

function partiPer(da, l, t, durata) {
    const questa = ++corsa;
    rotta = da && da.id !== l.id ? [da, l] : null;
    mappa.spilli.querySelectorAll(".lv-volo").forEach((v) => v.remove());
    const arrivo = () => {
        tratto = null;
        mappa.spilli.querySelectorAll(".lv-volo").forEach((v) => v.remove());
        mappa.voci(spilliDelViaggio());
        requestAnimationFrame(() => requestAnimationFrame(() => onda()));
    };
    if (!rotta || fermo()) { arrivo(); return; }
    const volo = crea("i", "lv-volo"), foto = crea("img");
    foto.alt = "";
    foto.src = miniatura(t.foto[0]);
    volo.append(foto);
    volo.style.transform = "translate(-200px, 0)";
    mappa.spilli.append(volo);
    tratto = 0;
    mappa.voci(spilliDelViaggio());
    const inizio = performance.now(), scritta = viaggio.querySelector(".lv-punto span");
    const passo = (ora) => {
        if (questa !== corsa) return;
        const q = Math.min(1, Math.max(0, ora - inizio) / durata), e = q < .5 ? 4 * q ** 3 : 1 - (-2 * q + 2) ** 3 / 2;
        if (scritta?.isConnected) scritta.textContent = gradi(da.lat + (l.lat - da.lat) * e, da.lon + (l.lon - da.lon) * e);
        if (q >= 1) { arrivo(); return; }
        tratto = e;
        mappa.ridisegna();
        requestAnimationFrame(passo);
    };
    requestAnimationFrame(passo);
}

function onda(chiave = null) {
    if (fermo()) return;
    const spillo = [...mappa.spilli.children].find((s) => s.gruppo && (chiave ? s.gruppo.dentro.some((v) => v.chiave === chiave) : s.gruppo.su));
    if (!spillo) return;
    for (const k of [0, 1]) {
        const una = crea("i", "lv-onda");
        spillo.append(una);
        muovi(una, [{ opacity: .9, transform: "scale(.6)" }, { opacity: 0, transform: "scale(2.3)" }], 760, k * 150)?.finished.finally(() => una.remove());
    }
}

function disegnaIlTragitto(linee, punto) {
    const tratti = [];
    const arco = (da, a, quanto, forza, adesso) => {
        const A = punto(da.lat, da.lon), B = punto(a.lat, a.lon);
        const K = [(A[0] + B[0]) / 2, (A[1] + B[1]) / 2 - Math.hypot(A[0] - B[0], A[1] - B[1]) * .24];
        const fra = (p, q) => [p[0] + (q[0] - p[0]) * quanto, p[1] + (q[1] - p[1]) * quanto];
        const uno = fra(A, K), fine = fra(uno, fra(K, B));
        tratti.push([`M${A[0].toFixed(1)} ${A[1].toFixed(1)}Q${uno[0].toFixed(1)} ${uno[1].toFixed(1)} ${fine[0].toFixed(1)} ${fine[1].toFixed(1)}`, forza, adesso]);
        return fine;
    };
    for (let k = Math.max(1, tappa - 7); k < tappa; k++) {
        const da = luogoDi(dati.tappe[k - 1]), a = luogoDi(dati.tappe[k]);
        if (da && a && da !== a) arco(da, a, 1, .12 + .5 * (1 - (tappa - k) / 7), false);
    }
    const [da, a] = tratto !== null && rotta ? rotta : [luogoDi(dati.tappe[tappa - 1]), luogoDi(dati.tappe[tappa])];
    if (da && a && da.id !== a.id) {
        const fine = arco(da, a, tratto ?? 1, 1, true);
        const volo = tratto !== null && mappa.spilli.querySelector(".lv-volo");
        if (volo) volo.style.transform = `translate(${fine[0] - 30}px, ${fine[1] - 30}px) scale(${(16 + 13 * Math.sin(Math.PI * Math.min(1, tratto * .5 + .5)) + 8 * Math.sin(Math.PI * tratto)) / 30})`;
    }
    tratti.forEach(([strada, forza, adesso], k) => {
        let una = linee.children[k];
        if (!una) {
            una = document.createElementNS("http://www.w3.org/2000/svg", "path");
            linee.append(una);
        }
        una.setAttribute("d", strada);
        una.classList.toggle("adesso", adesso);
        una.style.opacity = forza;
    });
    while (linee.children.length > tratti.length) linee.lastChild.remove();
}

function fermaLaRonda() {
    clearInterval(ronda);
    ronda = 0;
    striscia.classList.remove("va");
    const tasto = $("lv-comandi").querySelector('[data-fai="viaggia"]');
    tasto.classList.remove("va");
    tasto.setAttribute("aria-label", "Fai partire il viaggio");
}

function ronda_() {
    if (ronda) { fermaLaRonda(); return; }
    vaiAllaTappa(tappa >= dati.tappe.length - 1 ? 0 : tappa + 1);
    ronda = setInterval(() => {
        if (document.hidden) return;
        if (tappa >= dati.tappe.length - 1) fermaLaRonda();
        else vaiAllaTappa(tappa + 1);
    }, RIPOSO);
    striscia.classList.add("va");
    const tasto = $("lv-comandi").querySelector('[data-fai="viaggia"]');
    tasto.classList.add("va");
    tasto.setAttribute("aria-label", "Ferma il viaggio");
}

function mostraDaMettere(coda, stessa) {
    mappa.mostra(spilliDiTutti(), mira ? [70, 60, 20, 20] : [0, 470, 0, 0]);
    if (mira) {
        if (!stessa) mappa.inquadra(tuttiIPunti());
        return;
    }
    const voce = coda[quale];
    const prima = domanda.dataset.chiave;
    domanda.dataset.chiave = voce?.chiave || "fine";
    if (stessa && prima === domanda.dataset.chiave) return;
    if (!voce) {
        const torna = crea("button", "tasto-comando", "Torna ai luoghi");
        torna.type = "button";
        torna.dataset.fai = "viaggi";
        domanda.replaceChildren(crea("h2", "", "Tutti al loro posto"), crea("p", "", "Ogni luogo ha il suo punto, e gli scatti col GPS hanno un luogo."), torna);
        mappa.inquadra(tuttiIPunti());
        return;
    }
    const pezzi = [];
    if (coda.length > 1) {
        const quanto = crea("div", "lv-coda");
        quanto.setAttribute("aria-label", `${quale + 1} di ${coda.length}`);
        if (coda.length <= 12) {
            coda.forEach((_, k) => {
                const tasto = crea("button");
                tasto.type = "button";
                tasto.dataset.quale = String(k);
                tasto.setAttribute("aria-label", `${k + 1} di ${coda.length}`);
                if (k === quale) tasto.setAttribute("aria-current", "true");
                quanto.append(tasto);
            });
        } else quanto.append(crea("span", "numeri", `${numeroAParole(quale + 1)} di ${numeroAParole(coda.length)}`));
        pezzi.push(quanto);
    }
    const foto = crea("div", "lv-griglia");
    const fine = crea("footer"), dopo = crea("button", "tasto-comando", "Dopo");
    dopo.type = "button";
    dopo.dataset.fai = "salta";
    dopo.hidden = coda.length < 2;
    const modulo = crea("form");
    const campo = crea("input", "campo");
    campo.autocomplete = "off";
    if (voce.luogo) {
        foto.append(...voce.luogo.foto.map((f) => fotoDi([f.scatto_id, f.file_id, 1], voce.luogo.id)));
        campo.name = "coordinate";
        campo.placeholder = "Oppure le coordinate: 43.79, 11.82";
        campo.setAttribute("aria-label", "Coordinate");
        fine.append(dopo);
        modulo.append(campo, fine);
        pezzi.push(crea("h2", "", `Dov'è ${voce.luogo.nome}?`), crea("p", "", voce.luogo.percorso ? `${voce.luogo.percorso}. Clicca il punto sulla mappa.` : "Clicca il punto sulla mappa."), foto, modulo);
    } else {
        const g = voce.gruppo;
        foto.append(...g.foto.map((f) => fotoDi(f)));
        campo.name = "nome";
        campo.maxLength = 120;
        campo.placeholder = "Nome del luogo";
        campo.setAttribute("aria-label", "Nome del luogo");
        const vicini = crea("div", "lv-vicini");
        const quanto = (l) => Math.hypot((l.lat - g.lat) * 111.32, (l.lon - g.lon) * 111.32 * Math.cos(g.lat * Math.PI / 180));
        for (const l of [...dati.luoghi].sort((a, b) => quanto(a) - quanto(b)).slice(0, 3)) {
            const tasto = crea("button", "", l.nome);
            tasto.type = "button";
            tasto.dataset.lontano = String(l.id);
            const km = quanto(l);
            tasto.append(crea("small", "numeri", km < 10 ? `${km.toLocaleString("it-IT", { maximumFractionDigits: 1 })} km` : `${numeroAParole(Math.round(km))} km`));
            vicini.append(tasto);
        }
        const salva = crea("button", "tasto-comando principale", "Salva");
        salva.type = "submit";
        fine.append(dopo, salva);
        modulo.append(campo, vicini, fine);
        pezzi.push(crea("h2", "", "Che posto è?"), crea("p", "", [scattiAParole(g.scatti), anni(g.dal, g.al)].filter(Boolean).join(" · ")), foto, modulo);
    }
    domanda.replaceChildren(...pezzi);
    muovi(domanda, [{ opacity: 0, transform: "translateX(44px)" }, {}], 420);
    lettere(domanda.querySelector("h2"));
    [...foto.children].forEach((f, k) => muovi(f, [{ opacity: 0, transform: "translateY(26px) rotate(-8deg) scale(.6)" }, {}], 460, 110 + k * 45, MOLLA));
    if (voce.gruppo) mappa.vola(voce.gruppo.lat, voce.gruppo.lon, 60000);
    else mappa.inquadra(tuttiIPunti());
}

function inviaLeFoto(lat, lon, chiave) {
    const foto = [...domanda.querySelectorAll(".lv-foto img")];
    if (fermo() || !foto.length || domanda.hidden) return;
    const quadro = casa.getBoundingClientRect(), inizio = performance.now();
    const voli = foto.map((f, k) => {
        const r = f.getBoundingClientRect(), copia = crea("img", "lv-vola");
        copia.src = f.src;
        copia.alt = "";
        copia.style.cssText = `width:${r.width}px;height:${r.height}px;transform:translate(${r.left - quadro.left}px,${r.top - quadro.top}px)`;
        casa.append(copia);
        return { copia, x: r.left - quadro.left, y: r.top - quadro.top, mezzo: r.width / 2, dopo: k * 40 };
    });
    const passo = (ora) => {
        const [a, b] = mappa.punto(lat, lon);
        let vive = 0;
        for (const v of voli) {
            const q = Math.min(1, Math.max(0, ora - inizio - v.dopo) / 620), e = q < .5 ? 2 * q * q : 1 - (-2 * q + 2) ** 2 / 2;
            v.copia.style.transform = `translate(${v.x + (a - v.mezzo - v.x) * e}px,${v.y + (b - v.mezzo - v.y) * e - 90 * Math.sin(Math.PI * e)}px) rotate(${-24 * Math.sin(Math.PI * e)}deg) scale(${1 - .8 * e})`;
            v.copia.style.opacity = q > .9 ? (1 - q) * 10 : 1;
            if (q < 1) vive++;
        }
        if (vive) requestAnimationFrame(passo);
        else {
            voli.forEach((v) => v.copia.remove());
            onda(chiave);
        }
    };
    requestAnimationFrame(passo);
}

async function cambiato(testo, mossa = null) {
    await carica();
    document.dispatchEvent(new CustomEvent("albero-cambiato"));
    if (testo) avvisa(testo, false, mossa);
}

async function prova(lavoro) {
    try {
        await lavoro();
        return true;
    } catch (errore) {
        avvisa(errore.message || "Qualcosa non ha funzionato.", true);
        return false;
    }
}

const mettiIlPunto = (l, coordinate) => prova(async () => {
    const id = l.id;
    await mandaModulo("/api/luoghi/coordinate", { nodo_id: id, coordinate });
    const [lat, lon] = coordinate.replace(";", ",").split(",").map(Number);
    inviaLeFoto(lat, lon, `l${id}`);
    mira = null;
    await cambiato(`Ora so dov'è «${l.nome}».`);
    if (scheda === "viaggi") mostra();
});

function leggiLeCoordinate(testo) {
    const numeri = testo.replace(/(\d),(\d)/g, "$1.$2").match(/-?\d+(\.\d+)?/g);
    if (!numeri || numeri.length !== 2) {
        avvisa("Servono due numeri, per esempio 44.494, 11.343.", true);
        return null;
    }
    return numeri.join(", ");
}

function cliccatoIlVuoto(lat, lon) {
    const voce = scheda === "mettere" && !mira ? daMettere()[quale] : null;
    const l = mira || voce?.luogo;
    if (l) mettiIlPunto(l, `${lat.toFixed(6)}, ${lon.toFixed(6)}`);
}

const mettiIlGruppo = (campi) => prova(async () => {
    const { gruppo } = daMettere()[quale];
    const { dal, al } = giorniDelPeriodo();
    const esito = await mandaModulo("/api/luoghi/gruppo", { primo: gruppo.primo, quanti: gruppo.scatti, dal, al, ...campi });
    const arrivo = perId.get(esito.posto_id) || gruppo;
    inviaLeFoto(arrivo.lat, arrivo.lon, `l${esito.posto_id}`);
    await cambiato(`${scattiAParole(esito.messi)} in «${esito.nome}».`, esito.mossa);
});

async function sceltaLaZona([sud, ovest, nord, est]) {
    zone(false);
    const zona = [sud, ovest, nord, est].map((v) => v.toFixed(5)).join(",");
    const { dal, al } = giorniDelPeriodo();
    let trovati;
    try {
        trovati = await chiedi(`/api/tempo/zona?${new URLSearchParams({ zona, dal, al })}`);
    } catch (errore) {
        avvisa(errore.message, true);
        return;
    }
    if (!trovati.quanti) { avvisa("Nessuno scatto in questa zona."); return; }
    apri({
        titolo: `${scattiAParole(trovati.quanti)} in questa zona`, testo: "Dai un nome per farne un luogo, oppure guardali in Galleria.",
        segnaposto: "Nome del luogo", salva: "Fanne un luogo", galleria: trovati.galleria,
        foto: trovati.scatti.slice(0, 12).map((s) => [s.scatto_id, s.file_id, 1]),
        async fai(nome) {
            if (!nome.trim()) throw new Error("Scrivi un nome.");
            const nuovo = await mandaModulo("/api/luoghi/crea", { nome });
            const filtro = Object.fromEntries(new URL(trovati.galleria, window.location.origin).searchParams);
            const esito = await chiedi("/api/luoghi/scatti", {
                method: "POST", headers: { "content-type": "application/json" },
                body: JSON.stringify({ posto_id: nuovo.nodo_id, tutti_i_risultati: true, filtro }),
            });
            await cambiato(`${scattiAParole(esito.messi)} in «${nuovo.nome}».`, esito.mossa);
        },
    });
}

function zone(accese) {
    casa.querySelector('[data-fai="zona"]').setAttribute("aria-pressed", String(accese));
    mappa.zone(accese);
}

let aperta = null;

function apri(azione) {
    aperta = azione;
    finestra.querySelector("h2").textContent = azione.titolo;
    finestra.querySelector("[data-testo]").textContent = azione.testo || "";
    finestra.querySelector("[data-testo]").hidden = !azione.testo;
    finestra.querySelector("[data-guasto]").textContent = "";
    finestra.querySelector("[data-foto]").replaceChildren(...(azione.foto || []).map((f) => fotoDi(f)));
    finestra.querySelector(".lu-scelto")?.remove();
    const via = finestra.querySelector("[data-galleria]");
    via.hidden = !azione.galleria;
    if (azione.galleria) via.href = azione.galleria;
    const campo = finestra.querySelector("input");
    campo.hidden = Boolean(azione.senzaCampo);
    campo.value = azione.valore || "";
    campo.placeholder = azione.segnaposto || "";
    campo.setAttribute("aria-label", azione.segnaposto || azione.titolo);
    if (azione.lista) campo.dataset.scegliLuogo = "1";
    else delete campo.dataset.scegliLuogo;
    const salva = finestra.querySelector("[type=submit]");
    salva.textContent = azione.salva || "Salva";
    salva.disabled = false;
    salva.classList.toggle("pericolo", Boolean(azione.pericolo));
    finestra.showModal();
    if (azione.senzaCampo) salva.focus();
    else campo.select();
}

finestra.querySelector("form").addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const salva = finestra.querySelector("[type=submit]");
    salva.disabled = true;
    try {
        await aperta.fai(finestra.querySelector("input").value);
        finestra.close();
    } catch (errore) {
        finestra.querySelector("[data-guasto]").textContent = errore.message || "Qualcosa non ha funzionato.";
        salva.disabled = false;
    }
});

async function sceltoFra(testo, l) {
    const { luoghi } = await chiedi("/api/luoghi/elenco");
    const { perId: tutti, luogoScritto } = indiceDeiLuoghi(luoghi);
    const id = luogoScritto(testo);
    if (id === undefined) throw new Error("Non trovo questo luogo: sceglilo dall'elenco che compare mentre scrivi.");
    if (id === l.id) throw new Error("È lo stesso luogo: scegline un altro.");
    return id === null ? null : tutti.get(id);
}

const CAMBIA = {
    rinomina: (l) => ({
        titolo: "Cambia nome", valore: l.nome, segnaposto: "Nome",
        async fai(nome) {
            await mandaModulo("/api/luoghi/rinomina", { nodo_id: l.id, nome });
            await cambiato(`Ora si chiama «${nome.trim()}».`);
        },
    }),
    sposta: (l) => ({
        titolo: `Sposta «${l.nome}»`, segnaposto: "Dentro… (vuoto = in cima)", lista: true, salva: "Sposta",
        async fai(testo) {
            const dove = await sceltoFra(testo, l);
            await mandaModulo("/api/luoghi/sposta", { nodo_id: l.id, come: dove ? "figlio" : "radice", destinazione: dove ? dove.id : "" });
            await cambiato(dove ? `«${l.nome}» ora è dentro «${dove.nome}».` : `«${l.nome}» ora è in cima.`);
        },
    }),
    unisci: (l) => ({
        titolo: `Unisci «${l.nome}» a`, testo: "Tutti i suoi scatti passano all'altro luogo. Si può annullare.", segnaposto: "Quale luogo", lista: true, salva: "Unisci",
        async fai(testo) {
            const dove = await sceltoFra(testo, l);
            if (!dove) throw new Error("Scegli il luogo a cui unirlo.");
            const esito = await mandaModulo("/api/luoghi/unisci", { da: l.id, verso: dove.id });
            await cambiato(`«${l.nome}» unito a «${nomeCompleto(dove)}».`, esito.mossa);
        },
    }),
    elimina: (l) => ({
        titolo: `Elimina «${l.nome}»?`, testo: "Va nel cestino con i luoghi che ha dentro. Le foto restano.", senzaCampo: true, salva: "Elimina", pericolo: true,
        async fai() {
            await mandaModulo("/api/luoghi/cestina", { nodo_id: l.id });
            await cambiato(`«${l.nome}» è nel cestino. Gli scatti restano.`);
        },
    }),
};

function apriIlMenu(tasto) {
    const l = luogoDi(dati.tappe[tappa]);
    menu.querySelector('[data-cambia="punto"] span').textContent = "Cambia punto";
    menu.querySelector('[data-cambia="scollega"]').hidden = !l.a_mano;
    menu.querySelector("[data-pagina]").href = `/luoghi/${Number(l.id)}`;
    menu.showPopover();
    const r = tasto.getBoundingClientRect();
    menu.style.left = `${Math.max(12, Math.min(r.left, innerWidth - menu.offsetWidth - 12))}px`;
    menu.style.top = `${Math.min(r.bottom + 6, innerHeight - menu.offsetHeight - 12)}px`;
}

menu.addEventListener("click", (evento) => {
    const voce = evento.target.closest("[data-cambia]");
    if (!voce) return;
    menu.hidePopover();
    const l = luogoDi(dati.tappe[tappa]);
    if (!l) return;
    if (voce.dataset.cambia === "punto") mirare(l);
    else if (voce.dataset.cambia === "scollega") {
        prova(async () => {
            await mandaModulo("/api/luoghi/scollega", { nodo_id: l.id });
            await cambiato(`«${l.nome}» non ha più il punto messo a mano.`);
        });
    } else apri(CAMBIA[voce.dataset.cambia](l));
});

function mirare(l) {
    fermaLaRonda();
    mira = l;
    mostra();
    nota.querySelector("input").value = "";
    nota.querySelector("input").focus();
    muovi(nota, [{ opacity: 0, transform: "translate(-50%, -30px)" }, {}], 420, 0, MOLLA);
}

function smettiDiMirare() {
    mira = null;
    mostra();
}

function vaiAllaScheda(nuova) {
    if (nuova === scheda && !mira) return;
    scheda = nuova;
    mira = null;
    zone(false);
    delete domanda.dataset.chiave;
    mostra();
}

const FAI = {
    avvicina: () => mappa.zoom(1.8), allontana: () => mappa.zoom(1 / 1.8), tutta: () => mappa.inquadra(tuttiIPunti(), 800),
    zona(tasto) {
        const accesa = tasto.getAttribute("aria-pressed") !== "true";
        zone(accesa);
        if (accesa) avvisa("Trascina sulla mappa per scegliere una zona.");
    },
    prima() { fermaLaRonda(); vaiAllaTappa(tappa - 1); }, dopo() { fermaLaRonda(); vaiAllaTappa(tappa + 1); }, viaggia: ronda_,
    menu: apriIlMenu, punto: () => mirare(luogoDi(dati.tappe[tappa])), smetti: smettiDiMirare,
    salta() { quale = (quale + 1) % daMettere().length; mostra(); }, viaggi: () => vaiAllaScheda("viaggi"),
};

casa.addEventListener("click", (evento) => {
    const fai = evento.target.closest("[data-fai]");
    if (fai) { FAI[fai.dataset.fai](fai); return; }
    const una = evento.target.closest("[data-tappa]");
    if (una) { fermaLaRonda(); vaiAllaTappa(Number(una.dataset.tappa)); return; }
    const inCoda = evento.target.closest("[data-quale]");
    if (inCoda) { quale = Number(inCoda.dataset.quale); mostra(); return; }
    const vicino = evento.target.closest("[data-lontano]");
    if (vicino) { mettiIlGruppo({ posto_id: vicino.dataset.lontano }); return; }
    const spillo = evento.target.closest(".mv-spillo");
    if (spillo) cliccatoLoSpillo(spillo.gruppo);
});

function cliccatoLoSpillo(g) {
    if (mira) return;
    if (g.dentro.length > 1) { mappa.inquadra(g.dentro.map((v) => [v.lat, v.lon]), 700, 200000); return; }
    if (scheda === "viaggi") {
        const vicine = dati.tappe.map((t, k) => [t.luogo, k]).filter(([l]) => l === g.id).sort((a, b) => Math.abs(a[1] - tappa) - Math.abs(b[1] - tappa));
        if (!vicine.length || vicine[0][1] === tappa) window.location.href = inGalleria({ luogo: g.id });
        else { fermaLaRonda(); vaiAllaTappa(vicine[0][1]); }
        return;
    }
    if (g.ignoto) {
        quale = daMettere().findIndex((voce) => voce.chiave === `g${g.primo}`);
        mostra();
    } else if (daMettere()[quale]?.gruppo) mettiIlGruppo({ posto_id: g.id });
}

domanda.addEventListener("submit", (evento) => {
    evento.preventDefault();
    const voce = daMettere()[quale], { elements } = evento.target;
    if (voce.luogo) {
        const scritte = leggiLeCoordinate(elements.coordinate.value);
        if (scritte) mettiIlPunto(voce.luogo, scritte);
        return;
    }
    const nome = elements.nome.value.trim();
    if (!nome) { elements.nome.focus(); return; }
    mettiIlGruppo({ nome, lat: voce.gruppo.lat, lon: voce.gruppo.lon });
});
nota.addEventListener("submit", (evento) => {
    evento.preventDefault();
    const scritte = leggiLeCoordinate(evento.target.elements.coordinate.value);
    if (scritte) mettiIlPunto(mira, scritte);
});

schede.addEventListener("click", (evento) => {
    const voce = evento.target.closest("[data-scheda]");
    if (voce) vaiAllaScheda(voce.dataset.scheda);
});

$("lu-esito").addEventListener("click", (evento) => {
    const tasto = evento.target.closest("[data-annulla]");
    if (!tasto) return;
    tasto.disabled = true;
    prova(async () => cambiato(comeTornato(await mandaModulo("/api/luoghi/annulla", { mossa: tasto.dataset.annulla }))));
});

function detto() {
    const [a, b] = periodo.map((m) => ({ anno: m.slice(0, 4), mese: MESI[Number(m.slice(5)) - 1] }));
    if (periodo[0] === periodo[1]) return `${a.mese} ${a.anno}`;
    if (a.anno === b.anno) return a.mese === "gennaio" && b.mese === "dicembre" ? a.anno : `${a.mese.slice(0, 3)}–${b.mese.slice(0, 3)} ${a.anno}`;
    return `${a.mese.slice(0, 3)} ${a.anno} – ${b.mese.slice(0, 3)} ${b.anno}`;
}

function segnaIlPeriodo(scelto) {
    tempo.classList.toggle("su", Boolean(scelto));
    for (const barra of $("lv-mesi").children) barra.classList.toggle("in", Boolean(scelto) && barra.dataset.mese >= scelto[0] && barra.dataset.mese <= scelto[1]);
}

function disegnaIMesi() {
    if (!mesi.length && dati.mesi.length) {
        const quanti = new Map(dati.mesi), primo = dati.mesi[0][0], ultimo = dati.mesi.at(-1)[0];
        for (let anno = Number(primo.slice(0, 4)), mese = Number(primo.slice(5)); ;) {
            const chiave = `${anno}-${String(mese).padStart(2, "0")}`;
            if (chiave > ultimo) break;
            mesi.push([chiave, quanti.get(chiave) || 0]);
            if (++mese > 12) { mese = 1; anno++; }
        }
        const massimo = Math.max(...mesi.map((m) => m[1]));
        $("lv-mesi").replaceChildren(...mesi.map(([chiave, n], k) => {
            const barra = crea("i");
            barra.dataset.mese = chiave;
            barra.style.setProperty("--q", n ? Math.sqrt(n / massimo) * .88 + .12 : .05);
            muovi(barra, [{ transform: "scaleY(0)" }, {}], 360, Math.min(120 + k * 9, 700));
            return barra;
        }));
        const annate = [...new Set(mesi.map((m) => m[0].slice(0, 4)))], ogni = Math.ceil(annate.length / 9);
        $("lv-anni").replaceChildren(...annate.map((anno, k) => {
            const voce = crea("span", "numeri", k % ogni ? "" : anno);
            voce.dataset.anno = anno;
            voce.style.flex = String(mesi.filter((m) => m[0].startsWith(anno)).length);
            return voce;
        }));
        tempo.classList.toggle("fitto", mesi.length > 150);
        tempo.hidden = false;
    }
    segnaIlPeriodo(periodo);
    tempo.setAttribute("aria-valuetext", periodo ? detto() : "Tutti gli anni");
    $("lv-tutti").hidden = !periodo;
    if (periodo) $("lv-tutti").querySelector("b").textContent = detto();
}

function filtra(nuovo) {
    if (JSON.stringify(nuovo) === JSON.stringify(periodo)) { segnaIlPeriodo(periodo); return; }
    periodo = nuovo;
    quale = 0;
    disegnaIMesi();
    carica(false);
}

function meseSotto(evento) {
    const r = $("lv-mesi").getBoundingClientRect();
    return mesi[Math.max(0, Math.min(mesi.length - 1, Math.floor((evento.clientX - r.left) / r.width * mesi.length)))][0];
}

tempo.addEventListener("pointerdown", (evento) => {
    if (evento.button || !mesi.length) return;
    evento.preventDefault();
    const anno = evento.target.closest("[data-anno]")?.dataset.anno;
    const stesso = (a, b) => periodo && periodo[0] === a && periodo[1] === b;
    if (anno) {
        const suoi = mesi.filter((m) => m[0].startsWith(anno)), da = suoi[0][0], a = suoi.at(-1)[0];
        filtra(stesso(da, a) ? null : [da, a]);
        return;
    }
    const da = evento.shiftKey && periodo ? periodo[0] : meseSotto(evento);
    let a = meseSotto(evento);
    const scelto = () => (da <= a ? [da, a] : [a, da]);
    segnaIlPeriodo(scelto());
    const muove = (e) => {
        a = meseSotto(e);
        segnaIlPeriodo(scelto());
    };
    const lascia = () => {
        removeEventListener("pointermove", muove);
        removeEventListener("pointerup", lascia);
        filtra(stesso(...scelto()) ? null : scelto());
    };
    addEventListener("pointermove", muove);
    addEventListener("pointerup", lascia);
});
tempo.addEventListener("keydown", (evento) => {
    const passo = { ArrowLeft: -1, ArrowRight: 1 }[evento.key];
    if (!passo || !mesi.length) return;
    evento.preventDefault();
    evento.stopPropagation();
    const qui = periodo ? mesi.findIndex((m) => m[0] === periodo[0]) : passo > 0 ? -1 : mesi.length;
    const nuovo = mesi[Math.max(0, Math.min(mesi.length - 1, qui + passo))][0];
    filtra([nuovo, nuovo]);
});
$("lv-tutti").addEventListener("click", () => filtra(null));

let misureDelMolo = null, gonfie = [], passoDelMolo = 0;

function molo(x) {
    if (x === null) {
        for (const voce of gonfie) voce.style.scale = voce.style.translate = "";
        gonfie = [];
        return;
    }
    if (!misureDelMolo || misureDelMolo.largo !== striscia.clientWidth) {
        misureDelMolo = {
            largo: striscia.clientWidth, da: striscia.getBoundingClientRect().left,
            voci: [...striscia.children].map((v) => [v, v.offsetLeft + v.offsetWidth / 2, v.matches(".lv-tappa")]),
        };
    }
    const centro = striscia.scrollLeft + x - misureDelMolo.da, adesso = [];
    for (const [voce, meta, tappa_] of misureDelMolo.voci) {
        const d = meta - centro;
        if (Math.abs(d) > 1500) continue;
        adesso.push(voce);
        const g = Math.max(0, 1 - Math.abs(d) / 230), e = g * g * (3 - 2 * g);
        voce.style.scale = tappa_ && e ? (1 + .22 * e).toFixed(3) : "";
        voce.style.translate = `${(Math.max(-1, Math.min(1, d / 110)) * 20).toFixed(1)}px 0px`;
    }
    const vive = new Set(adesso);
    for (const voce of gonfie) if (!vive.has(voce)) voce.style.scale = voce.style.translate = "";
    gonfie = adesso;
}

striscia.addEventListener("pointermove", (evento) => {
    if (evento.pointerType !== "mouse" || fermo()) return;
    cancelAnimationFrame(passoDelMolo);
    passoDelMolo = requestAnimationFrame(() => molo(evento.clientX));
});
striscia.addEventListener("pointerleave", () => {
    cancelAnimationFrame(passoDelMolo);
    molo(null);
});
striscia.addEventListener("wheel", (evento) => {
    evento.preventDefault();
    striscia.scrollLeft += evento.deltaY + evento.deltaX;
}, { passive: false });
striscia.addEventListener("pointerover", (evento) => {
    const luogo = dati.tappe[evento.target.closest(".lv-tappa")?.dataset.tappa]?.luogo;
    for (const s of mappa.spilli.children) s.classList.toggle("eco", Boolean(luogo) && s.gruppo?.id === luogo);
});
striscia.addEventListener("pointerleave", () => { for (const s of mappa.spilli.children) s.classList.remove("eco"); });
mappa.spilli.addEventListener("pointerover", (evento) => {
    const luogo = evento.target.closest(".mv-spillo")?.gruppo?.id;
    striscia.classList.toggle("cerca", Boolean(luogo) && scheda === "viaggi");
    if (luogo) for (const voce of striscia.querySelectorAll(".lv-tappa")) voce.classList.toggle("suo", dati.tappe[voce.dataset.tappa]?.luogo === luogo);
});
mappa.spilli.addEventListener("pointerout", () => striscia.classList.remove("cerca"));

document.addEventListener("keydown", (evento) => {
    if (evento.defaultPrevented || evento.ctrlKey || evento.metaKey || evento.altKey) return;
    if (evento.key === "Escape" && !document.querySelector("dialog[open], :popover-open")) {
        if (mira) { evento.preventDefault(); smettiDiMirare(); return; }
        if (casa.classList.contains("mv-sceglie")) { evento.preventDefault(); zone(false); return; }
        if (scheda !== "viaggi" && !siStaScrivendo(evento.target)) { evento.preventDefault(); vaiAllaScheda("viaggi"); return; }
    }
    if (siStaScrivendo(evento.target) || document.querySelector("dialog[open]") || casa.hidden) return;
    if (evento.key === "+" || evento.key === "-") { evento.preventDefault(); mappa.zoom(evento.key === "+" ? 1.8 : 1 / 1.8); return; }
    if (scheda !== "viaggi" || mira) return;
    if (evento.key === "ArrowRight" || evento.key === "ArrowLeft") {
        evento.preventDefault();
        fermaLaRonda();
        vaiAllaTappa(tappa + (evento.key === "ArrowRight" ? 1 : -1));
    } else if (evento.key === " " && !evento.target.closest("button, a")) {
        evento.preventDefault();
        if (dati.tappe.length) ronda_();
    }
});

document.addEventListener("luoghi-cambiati", () => carica());
addEventListener("pagehide", fermaLaRonda);
if (window.location.hash === "#da-mettere" || window.location.hash === "#elenco") scheda = window.location.hash === "#elenco" ? "elenco" : "mettere";
carica(false);
