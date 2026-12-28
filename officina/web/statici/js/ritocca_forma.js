const PIATTA = { luce: 0, ombre: 0, contrasto: 0, colore: 0, calore: 0 };
const INTERO = { x: 0, y: 0, w: 1, h: 1, a: 0 };
const MINIMO = 0.12;
const FERMO_LUCE = 4;
const FERMO_GIRO = 0.25;
const NS = "http://www.w3.org/2000/svg";

function elemento(nome, attributi, ...figli) {
    const fatto = document.createElementNS(NS, nome);
    for (const [chiave, valore] of Object.entries(attributi)) fatto.setAttribute(chiave, valore);
    fatto.append(...figli);
    return fatto;
}

function canali(quale) {
    return elemento("feComponentTransfer", {}, ...["R", "G", "B"].map((c) => elemento(`feFunc${c}`, quale(c))));
}

function pezziDellaLuce(l) {
    const chiara = 1 + l.luce / 200, contrasto = 1 + l.contrasto / 140, calore = l.calore / 500;
    const potenza = 1 / (1 + l.ombre / 110 + (l.ombre < 0 ? l.ombre / -400 : 0));
    const guadagno = { R: chiara * (1 + calore), G: chiara, B: chiara * (1 - calore) };
    return [
        canali(() => ({ type: "gamma", exponent: potenza, amplitude: 1, offset: 0 })),
        canali((c) => ({ type: "linear", slope: guadagno[c], intercept: 0 })),
        canali(() => ({ type: "linear", slope: contrasto, intercept: (1 - contrasto) / 2 })),
        elemento("feColorMatrix", { type: "saturate", values: 1 + l.colore / 100 }),
    ];
}

function dentro(t, forma) {
    const coseno = Math.cos(t.a * Math.PI / 180), seno = Math.sin(t.a * Math.PI / 180);
    const cx = (t.x + t.w / 2) * forma, cy = t.y + t.h / 2;
    return [[-1, -1], [1, -1], [1, 1], [-1, 1]].every(([i, j]) => {
        const x = i * t.w / 2 * forma, y = j * t.h / 2;
        const a = cx + x * coseno + y * seno, b = cy - x * seno + y * coseno;
        return a > -1e-6 && a < forma + 1e-6 && b > -1e-6 && b < 1 + 1e-6;
    });
}

function finche(crea, forma) {
    let basso = 0, alto = 1;
    for (let giro = 0; giro < 24; giro++) {
        const mezzo = (basso + alto) / 2;
        if (dentro(crea(mezzo), forma)) basso = mezzo;
        else alto = mezzo;
    }
    return crea(basso);
}

function stringi(t, forma) {
    if (dentro(t, forma)) return t;
    return finche((k) => ({ ...t, w: t.w * k, h: t.h * k, x: t.x + t.w * (1 - k) / 2, y: t.y + t.h * (1 - k) / 2 }), forma);
}

function verso(da, a, forma) {
    if (dentro(a, forma)) return a;
    return finche((k) => Object.fromEntries(Object.keys(da).map((c) => [c, da[c] + (a[c] - da[c]) * k])), forma);
}

export function preparaLaForma(finestra, { ricorda, cambiata, avvisa }) {
    const qui = (quale) => finestra.querySelector(quale);
    const tutti = (quale) => [...finestra.querySelectorAll(quale)];
    const foglio = qui("[data-rt-foglio]"), riquadro = qui("[data-rt-riquadro]"), filtro = qui("#rt-luce");
    const vestiti = [qui("[data-rt-foto]"), qui("[data-rt-anteprima]")];
    let forma = 1, modo = "copri", taglio = INTERO, luce = PIATTA, partita = PIATTA, rapporto = "0";
    let presa = null, inCorsa = false, ferma = true, sotto = false, detto = false;

    const tagliata = () => Boolean(taglio.a) || taglio.w < 0.999 || taglio.h < 0.999;
    const illuminata = () => Object.keys(PIATTA).some((voce) => luce[voce] !== partita[voce]);

    function veste() {
        const fuori = modo !== "copri" && !sotto, accesa = !sotto && Object.values(luce).some(Boolean);
        filtro.replaceChildren(...pezziDellaLuce(luce));
        for (const vestito of vestiti) {
            vestito.style.transformOrigin = `${(taglio.x + taglio.w / 2) * 100}% ${(taglio.y + taglio.h / 2) * 100}%`;
            vestito.style.transform = fuori && taglio.a ? `rotate(${taglio.a}deg)` : "";
            vestito.style.filter = accesa ? "url(#rt-luce)" : "";
        }
        finestra.dataset.modo = modo;
        riquadro.hidden = sotto || (modo !== "rita" && !tagliata());
        Object.assign(riquadro.style, {
            left: `${taglio.x * 100}%`, top: `${taglio.y * 100}%`, width: `${taglio.w * 100}%`, height: `${taglio.h * 100}%`,
            transform: !fuori && taglio.a ? `rotate(${-taglio.a}deg)` : "",
        });
        tutti("[data-rt-m]").forEach((parte) => { parte.hidden = parte.dataset.rtM !== modo; });
        tutti("[data-rt-modo]").forEach((tasto) => {
            tasto.setAttribute("aria-pressed", String(tasto.dataset.rtModo === modo));
            tasto.disabled = ferma;
        });
        tutti("[data-rt-rapporto]").forEach((tasto) => {
            tasto.setAttribute("aria-pressed", String(tasto.dataset.rtRapporto === rapporto));
            tasto.disabled = ferma;
        });
        const giro = qui("[data-rt-giro]");
        giro.value = taglio.a;
        giro.disabled = ferma;
        qui("[data-rt-giro-valore]").textContent = `${taglio.a.toLocaleString("it-IT", { maximumFractionDigits: 1 })}°`;
        tutti("[data-rt-luce]").forEach((cursore) => {
            const valore = luce[cursore.dataset.rtLuce];
            cursore.value = valore;
            cursore.disabled = ferma;
            cursore.closest("label").querySelector("output").textContent = valore > 0 ? `+${valore}` : String(valore);
        });
        qui("[data-rt-dritta]").disabled = ferma || !tagliata();
        qui("[data-rt-spenta]").disabled = ferma || !Object.values(luce).some(Boolean);
    }

    const poi = () => { veste(); cambiata(); };

    function scegliRapporto(quale) {
        ricorda();
        rapporto = quale;
        const voluto = quale === "o" ? forma : Number(quale);
        if (voluto) {
            const u = voluto / forma;
            const nuovo = { ...taglio, w: u >= 1 ? 1 : u, h: u >= 1 ? 1 / u : 1 };
            nuovo.x = (1 - nuovo.w) / 2;
            nuovo.y = (1 - nuovo.h) / 2;
            taglio = stringi(nuovo, forma);
        }
        poi();
    }

    function trascina(evento) {
        if (!presa) return;
        const dx = (evento.clientX - presa.x) / presa.largo, dy = (evento.clientY - presa.y) / presa.alto, era = presa.taglio;
        const nuovo = { ...era };
        if (!presa.angolo) {
            nuovo.x += dx;
            nuovo.y += dy;
            if (dentro(nuovo, forma)) taglio = nuovo;
            else {
                taglio = verso(taglio, { ...taglio, x: nuovo.x }, forma);
                taglio = verso(taglio, { ...taglio, y: nuovo.y }, forma);
            }
        } else {
            const [verticale, orizzontale] = presa.angolo;
            const voluto = rapporto === "o" ? forma : Number(rapporto);
            nuovo.w = Math.max(MINIMO, era.w + (orizzontale === "w" ? -dx : dx));
            nuovo.h = Math.max(MINIMO, era.h + (verticale === "n" ? -dy : dy));
            if (voluto) nuovo.h = nuovo.w * forma / voluto;
            if (orizzontale === "w") nuovo.x = era.x + era.w - nuovo.w;
            if (verticale === "n") nuovo.y = era.y + era.h - nuovo.h;
            taglio = verso(voluto ? era : taglio, nuovo, forma);
        }
        veste();
    }

    function lascia() {
        if (!presa) return;
        presa = null;
        poi();
    }

    riquadro.addEventListener("pointerdown", (evento) => {
        if (modo !== "rita" || ferma || evento.button !== 0) return;
        evento.preventDefault();
        ricorda();
        const { width, height } = foglio.getBoundingClientRect();
        presa = { angolo: evento.target.dataset.rtAngolo || "", x: evento.clientX, y: evento.clientY, largo: width, alto: height, taglio };
        riquadro.setPointerCapture(evento.pointerId);
    });
    riquadro.addEventListener("pointermove", trascina);
    riquadro.addEventListener("pointerup", lascia);
    riquadro.addEventListener("pointercancel", lascia);

    finestra.addEventListener("input", (evento) => {
        const cursore = evento.target, voce = cursore.dataset.rtLuce;
        if (!voce && !cursore.hasAttribute("data-rt-giro")) return;
        if (!inCorsa) ricorda();
        inCorsa = true;
        const valore = Number(cursore.value);
        if (voce) luce = { ...luce, [voce]: Math.abs(valore) < FERMO_LUCE ? 0 : valore };
        else taglio = stringi({ ...taglio, a: Math.abs(valore) < FERMO_GIRO ? 0 : valore }, forma);
        poi();
    });
    finestra.addEventListener("change", () => { inCorsa = false; });

    finestra.addEventListener("click", (evento) => {
        const tasto = evento.target.closest("button");
        if (!tasto || tasto.disabled || ferma) return;
        if (tasto.dataset.rtModo) {
            modo = tasto.dataset.rtModo;
            if (modo === "rita" && !detto) {
                detto = true;
                avvisa("Il ritaglio diventa una foto nuova accanto a questa, che resta com'è.");
            }
            poi();
        } else if (tasto.dataset.rtRapporto) scegliRapporto(tasto.dataset.rtRapporto);
        else if (tasto.hasAttribute("data-rt-dritta")) {
            ricorda();
            taglio = INTERO;
            rapporto = "0";
            poi();
        } else if (tasto.hasAttribute("data-rt-spenta")) {
            ricorda();
            luce = PIATTA;
            poi();
        }
    });

    return {
        nuova() {
            forma = 1;
            modo = "copri";
            taglio = INTERO;
            luce = partita = PIATTA;
            rapporto = "0";
            presa = null;
            inCorsa = sotto = detto = false;
            ferma = true;
            qui("[data-rt-modi]").hidden = false;
            veste();
        },
        parti(larga, alta, valori, live) {
            forma = larga / alta;
            luce = partita = { ...PIATTA, ...valori };
            qui("[data-rt-modi]").hidden = Boolean(live);
        },
        ferma(si) {
            ferma = si;
            veste();
        },
        sotto(si) {
            sotto = si;
            veste();
        },
        copre: () => modo === "copri",
        stato: () => ({ taglio, luce, rapporto }),
        rimetti(prima) {
            ({ taglio, luce, rapporto } = prima);
            veste();
        },
        toccata: () => tagliata() || illuminata(),
        daSalvare: () => ({ luce: illuminata() ? luce : null, taglio: tagliata() ? taglio : null }),
        tagliata,
    };
}

const PROMEMORIA = "ritaglio.appena";

export function vaiAlRitaglio(ritaglio) {
    try { sessionStorage.setItem(PROMEMORIA, JSON.stringify(ritaglio)); } catch (errore) { }
    location.assign(`/scatto/${ritaglio.scatto}`);
}

export function ilRitaglioAppenaFatto() {
    try {
        const letto = JSON.parse(sessionStorage.getItem(PROMEMORIA) || "null");
        sessionStorage.removeItem(PROMEMORIA);
        return letto;
    } catch (errore) {
        return null;
    }
}
