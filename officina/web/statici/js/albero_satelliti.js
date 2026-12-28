import { chiedi, numeroAParole, scattiAParole } from "/statici/js/comune.js";
import { anima as animaLaBarra } from "/statici/js/barra_animata.js";
import { usa } from "/statici/js/albero_viste.js";
import "/statici/js/albero_vivo.js";

const PIANO = matchMedia("(prefers-reduced-motion: reduce)");
const fermo = () => PIANO.matches || document.body.classList.contains("senza-movimento");
const CURVA = "cubic-bezier(.65, 0, .35, 1)";
const LARGO_DEL_PANNELLO = 380;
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
    const lascia = crea("button", "an-lascia al-ic");
    lascia.type = "button";
    lascia.setAttribute("aria-label", "Chiudi il pannello");
    lascia.append(segno("x"));
    lascia.addEventListener("click", () => albero.lascia());
    corpo.append(lascia);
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

    function intero(w, h) {
        const RAGGI = [21, 10, 8], tondi = [{ k: "tutto", x: 0, y: 0, r: 56, tipo: "tutto", fai: apriOChiudi }], linee = [];
        const cammino = new Set(stato.scelto && nodo(stato.scelto) ? [stato.scelto, ...antenati(nodo(stato.scelto)).map((n) => n.id)] : []);
        const altezza = (l) => l.reduce((a, x) => a + x.alto, 0);
        const misura = (n, livello) => {
            const figli = figliDi(n.id).map((x) => misura(x, livello + 1)), r = RAGGI[Math.min(livello, 2)];
            return { nodo: n, livello, figli, r, largo: r * 2 + 14 + largo(n.nome, livello ? 500 : 650, livello ? 15 : 17) + largo(numeroAParole(n.esempi), 400, 14),
                alto: Math.max(livello ? 18 : 44, altezza(figli)) + (livello ? 0 : 4) };
        };
        const primi = figliDi(null).map((n) => misura(n, 0)), aDestra = h - 24, aSinistra = h - 76;
        let taglio = 0, minimo = Infinity;
        for (let i = 0; i <= primi.length; i++) {
            const quanto = Math.max(altezza(primi.slice(0, i)) / aDestra, altezza(primi.slice(i)) / aSinistra);
            if (quanto < minimo) { minimo = quanto; taglio = i; }
        }
        let destra = primi.slice(0, taglio), sinistra = primi.slice(taglio).reverse();
        const fusto = [];
        if (minimo > 1 / .84 && primi.length) {
            const bracci = [];
            let su = tondi[0], livello = primi;
            for (;;) {
                const grande = livello.reduce((a, x) => (x.alto > a.alto ? x : a));
                const fine = !grande.figli.length || grande.alto < altezza(livello) * .5 || fusto.length > 3;
                for (const x of livello) if (fine || x !== grande) bracci.push({ ...misura(x.nodo, 0), padre: su });
                if (fine) break;
                su = { nodo: grande.nodo, r: 30, x: 0, tipo: "fusto", livello: fusto.length, da: tondi[0], fai: () => albero.scegli(grande.nodo.id) };
                fusto.push(su);
                livello = grande.figli;
            }
            destra = [];
            sinistra = [];
            for (const x of bracci) (altezza(destra) <= altezza(sinistra) ? destra : sinistra).push(x);
            minimo = Math.max(altezza(destra), altezza(sinistra)) / aSinistra;
            tondi[0].y = 56 - (102 + fusto.length * 92) / 2;
            fusto.forEach((x, i) => {
                x.y = tondi[0].y + 102 + i * 92;
                tondi.push(x);
                linee.push([`M0 ${i ? fusto[i - 1].y + 54 : tondi[0].y + 56}L0 ${x.y - 30}`, cammino.has(x.nodo.id) ? "via" : ""]);
            });
        }
        const scala = Math.min(1 / minimo, 1.2), salto = fusto.length ? 0 : 13 / Math.max(.84, scala);
        let ovest = -60, est = 60;
        for (const [lato, verso] of [[destra, 1], [sinistra, -1]]) {
            const tutta = altezza(lato), larghe = [], colonne = [150];
            const conta = (x) => { larghe[x.livello] = Math.max(larghe[x.livello] || 0, x.largo); x.figli.forEach(conta); };
            lato.forEach(conta);
            larghe.forEach((x, i) => { colonne[i + 1] = colonne[i] + x + 44; });
            const appendi = (x, alto, rientro, padre) => {
                const parte = colonne[x.livello] + rientro, bordo = verso * parte, fine = verso * (parte + x.largo + 7);
                const o = { nodo: x.nodo, x: verso * (parte + x.r), y: alto + x.alto / 2, r: x.r, tipo: `ramo livello${Math.min(x.livello, 2)}${verso < 0 ? " sinistra" : ""}`,
                    livello: x.livello, da: padre?.nodo || padre, fine, fai: () => albero.scegli(x.nodo.id) };
                tondi.push(o);
                est = Math.max(est, fine);
                ovest = Math.min(ovest, fine);
                const a = padre ? padre.fine : 0, ya = padre ? padre.y : 0;
                linee.push([`M${a} ${ya}C${(a + bordo) / 2} ${ya} ${(a + bordo) / 2} ${o.y} ${bordo} ${o.y}`, cammino.has(x.nodo.id) ? "via" : ""]);
                let y = alto + (x.alto - altezza(x.figli)) / 2;
                for (const z of x.figli) { appendi(z, y, rientro, o); y += z.alto; }
            };
            let y = -tutta / 2 + verso * salto;
            for (const x of lato) {
                const u = Math.min(1, Math.abs(y - verso * salto + x.alto / 2) / (tutta / 2 || 1));
                appendi(x, y, fusto.length ? 0 : -64 * (1 - Math.sqrt(1 - u * u)), x.padre ? { ...x.padre, fine: verso * x.padre.r } : null);
                y += x.alto;
            }
        }
        if (misurata !== `${w} ${h}`) {
            misurata = `${w} ${h}`;
            vista.k = Math.max(.84, Math.min(scala, (w - 48) / (est - ovest)));
            vista.x = w / 2 - vista.k * (est + ovest) / 2;
            vista.y = (h - 26) / 2;
            applica(true);
        }
        metti(tondi, linee, prima === stato.scelto ? 1 : 0);
        strada.replaceChildren();
        const scelto = prima !== stato.scelto && tondi.find((o) => o.nodo && o.nodo.id === stato.scelto);
        if (scelto) {
            const bordi = [scelto.x - scelto.r, scelto.x + scelto.r, scelto.fine ?? scelto.x].map((x) => x * vista.k + vista.x);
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

    return { disegna };
}

usa((albero, vista) => (vista === "satelliti" ? satelliti(albero) : vista === "rami" ? inRighe(albero)
    : { disegna: pannelloSciolto(albero), copertina: () => "" }));
document.querySelectorAll(".mappa-nuova [data-barra-animata]").forEach(animaLaBarra);
