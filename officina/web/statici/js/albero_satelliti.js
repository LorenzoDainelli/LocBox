import { chiedi, numeroAParole, scattiAParole } from "/statici/js/comune.js";
import { anima as animaLaBarra } from "/statici/js/barra_animata.js";
import { usa } from "/statici/js/albero_viste.js";
import { preparaScheda } from "/statici/js/albero_scheda.js";
import "/statici/js/albero_vivo.js";

const PIANO = matchMedia("(prefers-reduced-motion: reduce)");
const fermo = () => PIANO.matches || document.body.classList.contains("senza-movimento");
const CURVA = "cubic-bezier(.65, 0, .35, 1)";
const LARGO_DEL_PANNELLO = 380;
const RAGGIO_DELLA_FOGLIA = 14;
const RIGA_DELLA_FOGLIA = 36;
const ARIA = 14;
const altoDelFusto = (quanti) => 102 + quanti * 92;
const pennello = document.createElement("canvas").getContext("2d");
const misure = new Map();

function largo(testo, peso, corpo) {
    const chiave = `${peso} ${corpo} ${testo}`;
    if (!misure.has(chiave)) {
        pennello.font = `${peso} ${corpo}px ${getComputedStyle(document.body).fontFamily}`;
        misure.set(chiave, pennello.measureText(testo).width);
    }
    return misure.get(chiave);
}

function crea(nome, classe = "", testo = null) {
    const cosa = document.createElement(nome);
    if (classe) cosa.className = classe;
    if (testo !== null) cosa.textContent = testo;
    return cosa;
}

const segno = (nome) => document.getElementById(`an-segno-${nome}`).content.cloneNode(true);

function copertineDi(albero, arrivate) {
    let tutte = {};
    const leggi = async () => {
        if (albero.genere === "oggetti") return;
        try {
            tutte = await chiedi(`/api/albero/copertine?genere=${albero.genere}`);
            arrivate();
        } catch (errore) {  }
    };
    leggi();
    document.addEventListener("albero-cambiato", leggi);
    return (id) => (tutte[id] ? `/miniatura/${Number(tutte[id])}` : "");
}

function pannelloSciolto(albero) {
    const corpo = albero.tela.parentElement;
    return () => corpo.classList.toggle("an-scelto", Boolean(albero.stato.scelto && albero.nodo(albero.stato.scelto)));
}

function inRighe(albero) {
    const aggiorna = pannelloSciolto(albero);
    const foto = copertineDi(albero, () => albero.disegna());
    return {
        disegna: aggiorna,
        copertina: (n) => (foto(n.id) ? `<img class="an-foto" src="${foto(n.id)}" alt="">` : '<i class="an-foto"></i>'),
    };
}

function satelliti(albero) {
    const { stato, tela, figliDi, nodo } = albero;
    const aggiornaIlPannello = pannelloSciolto(albero);
    const foto = copertineDi(albero, () => albero.disegna());
    const strato = crea("div", "an-strato");
    const mondo = crea("div", "an-mondo");
    const fili = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    const strada = crea("nav", "an-strada");
    const zoom = crea("div", "an-zoom");
    const sat = new Map();
    const vista = { x: 0, y: 0, k: 1 };
    let fuoco = null, tutti = false, misurata = "", presa = null, dove = "", scritti = "", prima = null;
    fili.setAttribute("aria-hidden", "true");
    strada.setAttribute("aria-label", "Dove sei nell'albero");
    for (const [cosa, testo] of [["meno", "−"], ["piu", "+"], ["tutto", "Intero"]]) {
        const tasto = crea("button", "", testo);
        tasto.type = "button";
        tasto.dataset.zoom = cosa;
        tasto.setAttribute("aria-label", { meno: "Allontana", piu: "Avvicina", tutto: "Mostra tutto l'albero" }[cosa]);
        zoom.append(tasto);
    }
    mondo.append(fili);
    strato.append(mondo, strada, zoom);
    tela.append(strato);
    tela.classList.add("con-satelliti");

    const antenati = (n) => {
        const sopra = [];
        for (let x = n && nodo(n.genitore); x && !sopra.includes(x); x = nodo(x.genitore)) sopra.unshift(x);
        return sopra;
    };
    const scendi = (n) => {
        let x = n;
        for (let f = figliDi(x.id); f.length === 1 && figliDi(f[0].id).length; f = figliDi(x.id)) [x] = f;
        return x;
    };
    const risali = (n) => {
        let x = nodo(n.genitore);
        while (x && figliDi(x.id).length === 1) x = nodo(x.genitore);
        return x || null;
    };
    const applica = (piano = false) => {
        mondo.classList.toggle("viaggia", piano && !fermo());
        mondo.style.transform = `translate(${vista.x}px, ${vista.y}px) scale(${vista.k})`;
    };

    function tondo(n) {
        const pezzi = crea("span"), src = foto(n.id);
        if (src) {
            const immagine = crea("img");
            immagine.src = src;
            immagine.alt = "";
            immagine.decoding = "async";
            immagine.draggable = false;
            pezzi.append(immagine);
        } else {
            const vuoto = crea("i", "an-vuoto");
            vuoto.append(segno(albero.genere));
            pezzi.append(vuoto);
        }
        return pezzi;
    }

    function ilTutto() {
        const pezzi = crea("span"), dentro = crea("div"), quanti = stato.nodi.filter((n) => stato.archiviati || !n.archiviato).length;
        dentro.append(crea("b", "", "Tutto"), crea("em", "", tutti ? "Chiudi" : `Apri ${numeroAParole(quanti)} ${albero.molti}`));
        pezzi.append(dentro);
        return pezzi;
    }

    function riempi(e, o) {
        const n = o.nodo, firma = [o.tipo, o.k ?? n?.id, n?.nome, n?.esempi, n?.corsia, n && foto(n.id), o.tipo.startsWith("fig") && Math.round(o.r), !n && tutti, !n && stato.nodi.length].join("|");
        if (e.firma === firma) return;
        e.firma = firma;
        const pezzi = [];
        if (o.k === "piu") pezzi.push(segno("piu"));
        else if (o.k === "tutto") pezzi.push(ilTutto());
        else if (!n) {
            const tondoVuoto = crea("span");
            tondoVuoto.append(segno("albero"));
            pezzi.push(tondoVuoto, crea("b", "", "Tutto"));
        } else {
            pezzi.push(tondo(n));
            if (!o.tipo.startsWith("nip")) {
                const nome = crea("b", "", n.nome), conto = numeroAParole(n.esempi);
                if (o.tipo.startsWith("fig")) nome.style.fontSize = `${Math.max(12, Math.min(16, 16 * (o.r * 2 - 12) / largo(n.nome, 600, 16))).toFixed(1)}px`;
                if (/^(ramo|fusto)/.test(o.tipo)) {
                    const em = crea("em", "", conto);
                    if (o.tipo.includes("sinistra")) nome.prepend(em); else nome.append(em);
                }
                pezzi.push(nome);
                if (/^(fig|centro)/.test(o.tipo)) pezzi.push(crea("small", "", conto));
                if (!o.tipo.startsWith("padre")) pezzi.push(crea("i", `an-punto ${n.corsia || ""}`));
            }
        }
        e.replaceChildren(...pezzi);
        e.setAttribute("aria-label", o.k === "piu" ? albero.nuovo : n ? `${n.nome}, ${scattiAParole(n.esempi)}`
            : o.k === "tutto" ? `Tutto: ${tutti ? "chiudi" : "apri"} tutti i rami` : "Torna a tutto l'albero");
    }

    function doveStanno() {
        const posti = new Map();
        for (const [chiave, e] of sat) {
            if (e.moto?.playState === "running") {
                const t = new DOMMatrix(getComputedStyle(e).transform);
                posti.set(chiave, { x: t.e, y: t.f, r: e.posto.r * t.a });
            } else posti.set(chiave, e.posto);
        }
        return posti;
    }

    function posa(e, o, da, nuovo, attesa) {
        const era = e.posto;
        if (era && !nuovo && era.x === o.x && era.y === o.y && era.r === o.r) return;
        e.posto = { x: o.x, y: o.y, r: o.r };
        e.style.width = e.style.height = `${o.r * 2}px`;
        e.style.margin = `${-o.r}px 0 0 ${-o.r}px`;
        e.style.transform = `translate(${o.x}px, ${o.y}px)`;
        if (!da || fermo()) return;
        e.moto?.cancel();
        e.moto = e.animate([{ transform: `translate(${da.x}px, ${da.y}px) scale(${da.r / o.r})` }, { transform: `translate(${o.x}px, ${o.y}px) scale(1)` }],
            { duration: 500, delay: attesa, easing: CURVA, fill: "backwards" });
        if (nuovo) e.animate([{ opacity: 0 }, {}], { duration: 240, delay: attesa, fill: "backwards" });
    }

    function metti(tondi, linee, attesa) {
        const era = doveStanno(), vivi = new Set();
        for (const o of tondi) {
            const chiave = o.k || `n${o.nodo.id}`;
            vivi.add(chiave);
            let e = sat.get(chiave);
            const nuovo = !e;
            if (nuovo) {
                e = crea("button");
                e.type = "button";
                mondo.append(e);
                sat.set(chiave, e);
            }
            e.className = `an-sat ${o.tipo}${o.nodo && stato.scelto === o.nodo.id ? " su" : ""}${o.nodo?.archiviato ? " archiviato" : ""}`;
            e.dataset.sat = o.nodo ? o.nodo.id : o.k === "piu" ? "" : 0;
            e.fai = o.fai;
            riempi(e, o);
            const partenza = nuovo ? { ...(o.da && (era.get(`n${o.da.id}`) || o.da) || { x: 0, y: 0 }), r: o.r * (attesa ? 1 : .2) } : era.get(chiave);
            posa(e, o, partenza, nuovo, attesa ? (o.livello || 0) * 70 : 0);
        }
        for (const [chiave, e] of sat) {
            if (vivi.has(chiave)) continue;
            sat.delete(chiave);
            e.style.opacity = 0;
            e.style.pointerEvents = "none";
            setTimeout(() => e.remove(), fermo() ? 0 : 260);
        }
        const disegno = linee.map((l) => l[0]).join("");
        if (disegno !== scritti) {
            scritti = disegno;
            fili.replaceChildren(...linee.map(([d]) => {
                const filo = document.createElementNS("http://www.w3.org/2000/svg", "path");
                filo.setAttribute("d", d);
                return filo;
            }));
            if (!fermo()) fili.animate([{ opacity: 0 }, { opacity: 0, offset: .5 }, { opacity: 1 }], attesa ? 760 : 520);
        }
        linee.forEach(([, classe], k) => fili.children[k].setAttribute("class", classe));
    }

    function orbita(w, h) {
        const centro = fuoco && nodo(fuoco), figli = figliDi(centro ? centro.id : null), n = figli.length + 1;
        const cx = w / 2 + (centro ? 50 : 0), cy = centro ? h / 2 + 22 : h / 2 - 24;
        const rx = Math.min(w / 2 - 130, centro ? 330 : 500), ry = Math.min(h / 2 - 118, centro ? 168 : 214);
        const massimo = Math.max(1, ...figli.map((x) => x.esempi)), tondi = [], linee = [];
        const TRATTI = 720, lungo = [0];
        for (let i = 1; i <= TRATTI; i++) {
            const a = i / TRATTI * 2 * Math.PI, b = (i - 1) / TRATTI * 2 * Math.PI;
            lungo.push(lungo.at(-1) + Math.hypot(rx * (Math.cos(a) - Math.cos(b)), ry * (Math.sin(a) - Math.sin(b))));
        }
        const giro = lungo.at(-1), inizio = lungo[Math.round(TRATTI * (centro ? 214 : 270) / 360)];
        const arco = centro ? giro - (inizio - lungo[Math.round(TRATTI * 146 / 360)]) : giro;
        const angolo = (i) => {
            const meta = (inizio + (centro ? i / Math.max(1, n - 1) : i / n) * arco) % giro;
            return lungo.findIndex((z) => z >= meta) / TRATTI * 2 * Math.PI;
        };
        if (centro) {
            const sopra = risali(centro);
            tondi.push({ nodo: centro, x: cx, y: cy, r: 74, tipo: "centro", fai: () => albero.scegli(centro.id) });
            tondi.push({ nodo: sopra, k: sopra ? null : "cima", x: Math.max(70, Math.min(cx - rx - 96, 92)), y: cy, r: 36, tipo: "padre", fai: () => entra(sopra) });
            linee.push([tondi[1], tondi[0], "sopra"]);
        } else tondi.push({ k: "tutto", x: cx, y: cy, r: 66, tipo: "tutto", fai: apriOChiudi });
        const mezzo = tondi[0];
        figli.forEach((x, i) => {
            const a = angolo(i), base = centro ? 50 : 43 + Math.max(0, 26 - Math.max(0, figli.length - 3) * 4);
            const o = { nodo: x, x: cx + rx * Math.cos(a), y: cy + ry * Math.sin(a), r: base + Math.round((centro ? 10 : 9) * Math.sqrt(x.esempi / massimo)),
                tipo: "figlio", da: { x: cx, y: cy }, fai: () => entra(x, true) };
            tondi.push(o);
            linee.push([mezzo, o, stato.scelto === x.id ? "via" : ""]);
            const nipoti = figliDi(scendi(x).id).slice(0, 9), verso = Math.atan2(Math.sin(a) * ry * 1.5, Math.cos(a) * rx);
            const apertura = Math.min(.42, 2.2 / Math.max(1, nipoti.length));
            nipoti.forEach((y, j) => {
                const b = verso + (j - (nipoti.length - 1) / 2) * apertura, d = o.r + 20;
                const piccolo = { nodo: y, x: o.x + Math.cos(b) * d, y: o.y + Math.sin(b) * d, r: y.esempi ? 11 : 7, tipo: "nipote", da: o, fai: () => entra(y, true) };
                tondi.push(piccolo);
                linee.push([o, piccolo, "nipote"]);
            });
        });
        const a = angolo(n - 1);
        tondi.push({ k: "piu", x: cx + rx * Math.cos(a), y: cy + ry * Math.sin(a), r: 28, tipo: "piu", da: { x: cx, y: cy }, fai: () => albero.crea(centro ? centro.id : 0) });
        metti(tondi, linee.map(([da, al, classe]) => [`M${da.x} ${da.y}L${al.x} ${al.y}`, classe]), 0);
        const briciole = centro ? [["Tutto", null], ...antenati(centro).map((x) => [x.nome, x])] : [];
        strada.replaceChildren(...briciole.flatMap(([nome, x]) => {
            const tasto = crea("button", "", nome);
            tasto.type = "button";
            tasto.onclick = () => entra(x);
            return [tasto, crea("i", "", "/")];
        }), ...(centro ? [crea("b", "", centro.nome)] : []));
    }

    function larghezzaDi(n, r, livello) {
        return Math.ceil(r * 2 + 14 + largo(n.nome, livello ? 500 : 650, livello ? 15 : 17) + largo(numeroAParole(n.esempi), 400, 14));
    }

    function disponi(w, h) {
        const sotto = new Map();
        const figli = (id) => {
            if (!sotto.has(id)) sotto.set(id, figliDi(id));
            return sotto.get(id);
        };
        const pieno = (n) => figli(n.id).length > 0;
        const altezza = (l) => l.reduce((a, x) => a + x.alto, 0) + ARIA * Math.max(0, l.length - 1);
        const conFigli = (figliSuoi, livello, colonne, teste) => {
            const foglie = figliSuoi.filter((x) => !pieno(x)), rami = figliSuoi.filter(pieno).map((x) => blocco(x, livello + 1, colonne));
            const quante = Math.min(colonne, foglie.length), righe = quante ? Math.ceil(foglie.length / quante) : 0, dove = [0];
            for (let c = 0; c < quante; c++) {
                const larga = Math.max(...foglie.filter((_, i) => i % quante === c).map((x) => larghezzaDi(x, RAGGIO_DELLA_FOGLIA, 2)));
                dove.push(dove[c] + larga + (c < quante - 1 ? 20 : 0));
            }
            const altoFigli = altezza(rami) + (rami.length && righe ? ARIA : 0) + righe * RIGA_DELLA_FOGLIA;
            const altoTeste = teste.reduce((a, x) => a + x.riga, 0);
            return { teste, rami, foglie, quante, righe, dove, altoFigli, altoTeste, alto: Math.max(altoFigli, altoTeste) };
        };
        const blocco = (n, livello, colonne) => {
            const catena = [n];
            for (let f = figli(n.id); f.length === 1 && pieno(f[0]); f = figli(f[0].id)) catena.push(f[0]);
            return conFigli(figli(catena.at(-1).id), livello, colonne, catena.map((x, i) => {
                const r = livello || i ? 16 : 22;
                return { nodo: x, r, riga: r * 2 + 8, larga: larghezzaDi(x, r, livello || i ? 1 : 0) };
            }));
        };
        const sfusi = (l, colonne, padre) => {
            const pieni = l.filter(pieno).map((x) => blocco(x, 0, colonne)), vuoti = l.filter((x) => !pieno(x));
            if (vuoti.length) pieni.push(conFigli(vuoti, 0, colonne, []));
            return pieni.map((x) => ({ ...x, padre }));
        };
        const primi = figli(null), dorsale = [];
        for (let l = primi; l.length && dorsale.length < 5; l = figli(dorsale.at(-1).id)) {
            const pesi = l.map((n) => [blocco(n, 0, 1).alto, n]).sort((a, b) => b[0] - a[0]);
            if (!pieno(pesi[0][1]) || pesi[0][0] < pesi.reduce((a, x) => a + x[0], 0) * .5) break;
            dorsale.push(pesi[0][1]);
        }
        let migliore = null;
        for (let quanti = 0; quanti <= dorsale.length; quanti++) {
            const fusto = dorsale.slice(0, quanti);
            for (let colonne = 1; colonne <= 8; colonne++) {
                const blocchi = [null, ...fusto].flatMap((padre, i) =>
                    sfusi(figli(padre ? padre.id : null).filter((x) => x !== fusto[i]), colonne, padre ? padre.id : 0));
                const lati = [1, -1].map((verso) => ({ verso, blocchi: [] }));
                for (const x of blocchi) lati[altezza(lati[0].blocchi) <= altezza(lati[1].blocchi) ? 0 : 1].blocchi.push(x);
                for (const lato of lati) {
                    const teste = [];
                    const conta = (x, livello) => {
                        teste[livello] = Math.max(teste[livello] || 0, ...x.teste.map((t) => t.larga));
                        x.rami.forEach((y) => conta(y, livello + 1));
                    };
                    lato.blocchi.forEach((x) => conta(x, 0));
                    lato.colonne = [130];
                    teste.forEach((x, i) => { lato.colonne[i + 1] = lato.colonne[i] + (x ? x + 46 : 0); });
                    const fin = (x, livello) => Math.max(lato.colonne[livello] + Math.max(0, ...x.teste.map((t) => t.larga)),
                        x.foglie.length ? lato.colonne[livello + (x.teste.length ? 1 : 0)] + x.dove.at(-1) : 0, ...x.rami.map((y) => fin(y, livello + 1)));
                    lato.fino = Math.max(80, ...lato.blocchi.map((x) => fin(x, 0)));
                    lato.alto = altezza(lato.blocchi);
                }
                const alto = Math.max(lati[0].alto, lati[1].alto, fusto.length ? altoDelFusto(fusto.length) + 24 : 112);
                const scala = Math.min(1.15, (w - 48) / (lati[0].fino + lati[1].fino), (h - 84) / alto);
                if (!migliore || scala > migliore.scala + .004) migliore = { primi: lati, fusto, alto, est: lati[0].fino, ovest: -lati[1].fino, scala };
            }
        }
        return migliore;
    }

    function intero(w, h) {
        const cammino = new Set(stato.scelto && nodo(stato.scelto) ? [stato.scelto, ...antenati(nodo(stato.scelto)).map((n) => n.id)] : []);
        const { primi, fusto, alto, est, ovest, scala } = disponi(w, h);
        const tondi = [{ k: "tutto", x: 0, y: 0, r: 56, tipo: "tutto", fai: apriOChiudi }], linee = [];
        const via = (...chi) => (chi.some((n) => cammino.has(n.id)) ? "via" : "");
        tondi[0].y = fusto.length ? 56 - altoDelFusto(fusto.length) / 2 : 0;
        const madri = new Map([[0, tondi[0]]]);
        fusto.forEach((n, i) => {
            const su = tondi[i], o = { nodo: n, x: 0, y: tondi[0].y + 102 + i * 92, r: 30, tipo: "fusto", livello: i, da: tondi[0], fai: () => albero.scegli(n.id) };
            linee.push([`M0 ${su.y + (i ? 54 : 56)}L0 ${o.y - 30}`, via(n)]);
            tondi.push(o);
            madri.set(n.id, o);
        });
        const curva = (xa, ya, xb, yb) => `M${xa} ${ya}C${(xa + xb) / 2} ${ya} ${(xa + xb) / 2} ${yb} ${xb} ${yb}`;
        const posaIlNodo = (n, parte, y, r, larga, livello, verso, da) => {
            const o = { nodo: n, x: verso * (parte + r), y, r, tipo: `ramo livello${livello}${verso < 0 ? " sinistra" : ""}`,
                livello: da.livello + 1 || 0, da: da.nodo || da, fine: verso * (parte + larga), fai: () => albero.scegli(n.id) };
            tondi.push(o);
            return o;
        };
        const posaIlBlocco = (blocco, cima, colonne, livello, verso, padre, uscita) => {
            const mezzo = cima + blocco.alto / 2, bordo = colonne[livello];
            let chi = padre, fine = uscita, y = mezzo;
            if (blocco.teste.length) {
                y = mezzo - blocco.altoTeste / 2;
                blocco.teste.forEach((testa, i) => {
                    y += testa.riga / 2;
                    const o = posaIlNodo(testa.nodo, bordo + blocco.teste[0].r - testa.r, y, testa.r, testa.larga, livello || i ? 1 : 0, verso, chi);
                    linee.push([i ? `M${o.x} ${chi.y + chi.r}L${o.x} ${y - testa.r}` : curva(uscita, padre.y, verso * bordo, y), via(testa.nodo)]);
                    chi = o;
                    fine = o.fine + verso * 6;
                    y += testa.riga / 2;
                });
            }
            let sotto = mezzo - blocco.altoFigli / 2;
            for (const ramo of blocco.rami) {
                posaIlBlocco(ramo, sotto, colonne, livello + 1, verso, chi, fine);
                sotto += ramo.alto + ARIA;
            }
            if (!blocco.foglie.length) return;
            const parte = colonne[livello + (blocco.teste.length ? 1 : 0)], righe = blocco.righe;
            const inizio = sotto + RIGA_DELLA_FOGLIA / 2, ultima = inizio + (righe - 1) * RIGA_DELLA_FOGLIA, graffa = verso * (parte - 12);
            const acceso = via(...blocco.foglie);
            linee.push([curva(fine, chi.y, graffa, (inizio + ultima) / 2), acceso]);
            if (righe > 1) {
                linee.push([`M${verso * (parte - 3)} ${inizio}Q${graffa} ${inizio} ${graffa} ${inizio + 9}L${graffa} ${ultima - 9}Q${graffa} ${ultima} ${verso * (parte - 3)} ${ultima}`, acceso]);
            } else linee.push([`M${graffa} ${inizio}L${verso * (parte - 3)} ${inizio}`, acceso]);
            blocco.foglie.forEach((n, i) => {
                const colonna = i % blocco.quante;
                posaIlNodo(n, parte + blocco.dove[colonna], inizio + Math.floor(i / blocco.quante) * RIGA_DELLA_FOGLIA, RAGGIO_DELLA_FOGLIA,
                    larghezzaDi(n, RAGGIO_DELLA_FOGLIA, 2), 2, verso, chi);
            });
        };
        for (const lato of primi) {
            let y = -lato.alto / 2;
            for (const blocco of lato.blocchi) {
                const padre = madri.get(blocco.padre);
                posaIlBlocco(blocco, y, lato.colonne, 0, lato.verso, padre, lato.verso * padre.r);
                y += blocco.alto + ARIA;
            }
        }
        if (misurata !== `${w} ${h}`) {
            misurata = `${w} ${h}`;
            vista.k = Math.max(.84, scala);
            vista.x = w / 2 - vista.k * (est + ovest) / 2;
            vista.y = alto * vista.k > h - 100 ? h / 2 : (h - 26) / 2;
            applica(true);
        }
        metti(tondi, linee, prima === stato.scelto ? 1 : 0);
        strada.replaceChildren();
        const scelto = prima !== stato.scelto && tondi.find((o) => o.nodo && o.nodo.id === stato.scelto);
        if (scelto) {
            const suoi = new Set([scelto.nodo.id, ...(scelto.tipo === "fusto" ? [] : albero.discendenti(scelto.nodo).map((n) => n.id))]);
            const bordi = tondi.filter((o) => o.nodo && suoi.has(o.nodo.id)).flatMap((o) => [o.x - o.r, o.x + o.r, o.fine ?? o.x]).map((x) => x * vista.k + vista.x);
            const y = scelto.y * vista.k + vista.y, tetto = w - LARGO_DEL_PANNELLO - 24;
            let dx = Math.min(0, tetto - Math.max(...bordi));
            if (Math.min(...bordi) + dx < 20) dx = 20 - Math.min(...bordi);
            const dy = y < 40 ? 40 - y : Math.min(0, h - 90 - y);
            if (dx || dy) { vista.x += dx; vista.y += dy; applica(true); }
        }
    }

    function disegna() {
        aggiornaIlPannello();
        const w = tela.clientWidth, h = tela.clientHeight;
        if (!w || !h) return;
        if (fuoco && !nodo(fuoco)) fuoco = null;
        const scelto = stato.scelto && nodo(stato.scelto);
        if (scelto && prima !== stato.scelto && !tutti) {
            const inVista = scelto.id === fuoco || scelto.genitore === fuoco;
            if (!inVista) fuoco = figliDi(scelto.id).length ? scelto.id : scelto.genitore;
        }
        strato.classList.toggle("intero", tutti);
        const modo = tutti ? "intero" : "orbita";
        if (modo !== dove && dove) {
            misurata = "";
            if (!tutti) { Object.assign(vista, { x: 0, y: 0, k: 1 }); applica(true); }
        }
        dove = modo;
        if (tutti) intero(w, h);
        else orbita(w - (scelto ? LARGO_DEL_PANNELLO : 0), h);
        prima = stato.scelto;
    }

    function entra(n, conPannello = false) {
        const meta = n && conPannello ? scendi(n) : n;
        if (!meta || figliDi(meta.id).length) fuoco = meta ? meta.id : null;
        if (n && conPannello) albero.scegli(meta.id);
        else albero.lascia();
    }

    function apriOChiudi() {
        tutti = !tutti;
        if (!tutti) fuoco = null;
        albero.disegna();
    }

    function ingrandisci(quanto, x = tela.clientWidth / 2, y = tela.clientHeight / 2) {
        const k = Math.max(.35, Math.min(2.2, vista.k * quanto));
        vista.x = x - (x - vista.x) * k / vista.k;
        vista.y = y - (y - vista.y) * k / vista.k;
        vista.k = k;
    }

    strato.addEventListener("wheel", (evento) => {
        evento.preventDefault();
        evento.stopPropagation();
        if (!tutti) return;
        const r = strato.getBoundingClientRect();
        ingrandisci(1.0016 ** -Math.max(-60, Math.min(60, evento.deltaY)), evento.clientX - r.left, evento.clientY - r.top);
        applica();
    }, { passive: false });
    zoom.addEventListener("click", (evento) => {
        const cosa = evento.target.closest("[data-zoom]")?.dataset.zoom;
        if (cosa === "tutto") { misurata = ""; albero.disegna(); }
        else if (cosa) { ingrandisci(cosa === "piu" ? 1.3 : 1 / 1.3); applica(true); }
    });

    const sotto = (evento) => document.elementsFromPoint(evento.clientX, evento.clientY).find((x) => x.classList?.contains("an-sat") && x !== presa?.e);
    const buono = (e) => {
        if (!e || e.dataset.sat === "") return null;
        const id = Number(e.dataset.sat);
        if (id === (presa.nodo.genitore || 0) || id === presa.nodo.id || presa.vietati.has(id)) return null;
        return id;
    };

    function finisci() {
        presa?.volo?.remove();
        presa?.e.classList.remove("preso");
        presa?.qui?.classList.remove("qui");
        presa = null;
        tela.classList.remove("trascina");
        removeEventListener("pointermove", segui);
        removeEventListener("pointerup", lascia);
        removeEventListener("pointercancel", finisci);
    }

    function segui(evento) {
        if (presa.mappa) {
            vista.x = presa.vx + evento.clientX - presa.x;
            vista.y = presa.vy + evento.clientY - presa.y;
            applica();
            return;
        }
        if (!presa.volo) {
            if (Math.hypot(evento.clientX - presa.x, evento.clientY - presa.y) < 6 || !presa.nodo) return;
            presa.vietati = new Set(albero.discendenti(presa.nodo).map((n) => n.id));
            presa.volo = crea("div", "an-volo", presa.nodo.nome);
            document.body.append(presa.volo);
            presa.e.classList.add("preso");
            tela.classList.add("trascina");
        }
        presa.volo.style.transform = `translate(${evento.clientX + 14}px, ${evento.clientY + 12}px)`;
        const e = sotto(evento), qui = buono(e) === null ? null : e;
        if (qui !== presa.qui) {
            presa.qui?.classList.remove("qui");
            qui?.classList.add("qui");
            presa.qui = qui;
        }
    }

    function lascia(evento) {
        const { volo, nodo: chi, e, mappa } = presa;
        const id = volo ? buono(sotto(evento)) : null;
        finisci();
        if (mappa) return;
        if (!volo) { if (e.contains(document.elementFromPoint(evento.clientX, evento.clientY))) e.fai(); return; }
        if (id === null) albero.avvisa("Torna dov'era: il vuoto significa annulla");
        else albero.conferma(chi, { tipo: "quadratino", id }, evento.clientX, evento.clientY);
    }

    strato.addEventListener("mousedown", (evento) => evento.stopPropagation());
    strato.addEventListener("pointerdown", (evento) => {
        if (evento.button || presa) return;
        const e = evento.target.closest(".an-sat");
        if (!e && (!tutti || evento.target.closest("button"))) return;
        evento.preventDefault();
        presa = { e: e || strato, mappa: !e, nodo: e && nodo(Number(e.dataset.sat)), x: evento.clientX, y: evento.clientY, vx: vista.x, vy: vista.y };
        addEventListener("pointermove", segui);
        addEventListener("pointerup", lascia);
        addEventListener("pointercancel", finisci);
    });
    mondo.addEventListener("click", (evento) => {
        if (!evento.detail) evento.target.closest(".an-sat")?.fai();
    });
    document.addEventListener("keydown", (evento) => {
        if (evento.key !== "Escape" || !presa?.volo) return;
        evento.preventDefault();
        evento.stopImmediatePropagation();
        finisci();
        albero.avvisa("Trascinamento annullato");
    }, true);
    new ResizeObserver(() => { if (albero.attiva()) albero.disegna(); }).observe(tela);
    document.addEventListener("albero-chiuso", () => { finisci(); });

    return { disegna, cima: () => entra(null) };
}

usa((albero, vista) => {
    const quale = vista === "satelliti" ? satelliti(albero) : vista === "rami" ? inRighe(albero)
        : { disegna: pannelloSciolto(albero), copertina: () => "" };
    albero.cima = quale.cima;
    return Object.assign(quale, preparaScheda(albero));
});
document.querySelectorAll(".mappa-nuova [data-barra-animata]").forEach(animaLaBarra);
