import { movimentoAcceso } from "./comune.js";
import { CAMBIO, INSIEME, MOLLA, muovi, rolla, sale, saleInFila, via } from "./moti.js";

const tutti = (cosa, dove = document) => [...dove.querySelectorAll(cosa)];
const uno = (cosa, dove = document) => dove.querySelector(cosa);
const siVede = (cosa) => cosa.offsetWidth > 0;

function daAltrove(cosa, da, durata = 520, attesa = 0, altro = {}) {
    const ora = cosa.getBoundingClientRect();
    if (!ora.width || !da) return null;
    return muovi(cosa, [
        { transformOrigin: "0 0", transform: `translate(${da.left - ora.left}px, ${da.top - ora.top}px) scale(${da.width / ora.width}, ${da.height / ora.height})`, ...altro },
        { transformOrigin: "0 0", transform: "none" },
    ], durata, attesa, INSIEME);
}

function fantasma(sorgente, posto, passi, durata, attesa = 0, curva = INSIEME) {
    if (!movimentoAcceso() || !posto.width) return Promise.resolve();
    const foto = new Image();
    foto.src = sorgente;
    foto.alt = "";
    foto.className = "lv-fantasma";
    foto.style.cssText = `left:${posto.left}px;top:${posto.top}px;width:${posto.width}px;height:${posto.height}px`;
    document.body.append(foto);
    return via(foto, passi, durata, curva, attesa);
}

function ilMiglioramento() {
    const griglia = uno("#qualita [data-griglia]");
    let prima = null;
    const laFoto = () => uno(".mv-scena .mg-foto");
    const entra = () => {
        const foto = laFoto();
        if (foto) {
            muovi(foto, [{ opacity: 0, transform: "translateY(14px)" }, {}], 420);
            saleInFila(tutti(".mv-scena .mg-scena-dati > *"));
        }
        tutti(".mg-avviso, .qa-testa").forEach((cosa, k) => sale(cosa, k + 3));
    };
    const pannello = () => {
        saleInFila(tutti(".mg-pannello:not([hidden]) :is(.righe-coda > li, .mg-mosaico > img)").filter(siVede).slice(0, 24));
    };
    document.addEventListener("miglioramento-cambiato", () => {
        const foto = laFoto();
        const posto = foto?.getBoundingClientRect();
        prima = foto && posto.width ? { src: uno("img", foto).getAttribute("src"), posto } : null;
    }, true);
    document.addEventListener("miglioramento-rinfrescato", () => {
        const foto = laFoto();
        const nuova = foto && uno("img", foto).getAttribute("src");
        if (prima && prima.src !== nuova) {
            fantasma(prima.src, prima.posto, [{}, { opacity: 0, transform: "translateX(-36px) scale(.94)" }], 380, 240);
            if (foto && siVede(foto)) muovi(foto, [{ opacity: 0, transform: "translateY(14px)" }, {}], 420, 240);
            saleInFila(tutti(".mv-scena .mg-scena-dati > *"));
        }
        pannello();
    });
    document.addEventListener("click", (evento) => {
        if (evento.target.closest("[data-mg-scheda]")) requestAnimationFrame(pannello);
    });
    let barre = false;
    new MutationObserver(() => {
        const voti = tutti("#qualita [data-voti] > * > i");
        if (barre || !voti.length) return;
        barre = true;
        voti.forEach((barra, k) => muovi(barra, [{ transform: "scaleX(0)", transformOrigin: "0 0" }, { transform: "none", transformOrigin: "0 0" }], 560, k * 90));
    }).observe(uno("#qualita [data-voti]"), { childList: true });
    if (griglia) {
        new MutationObserver((cambi) => {
            const daCapo = cambi.some((cambio) => cambio.removedNodes.length) || cambi.some((cambio) => cambio.addedNodes[0] === griglia.firstChild);
            if (!daCapo) return;
            [...griglia.children].slice(0, 20).forEach((scheda, k) => muovi(scheda, [{ opacity: 0, transform: "translateY(14px) scale(.96)" }, {}], 560, k * 28));
        }).observe(griglia, { childList: true });
    }
    entra();
    pannello();
}

function laRevisione() {
    const lati = () => tutti(".rivedi-lato").filter(siVede);
    let verso = null;
    let decisa = null;
    const quale = () => tutti("[data-rv-striscia] > button").findIndex((tasto) => tasto.hasAttribute("aria-current"));
    const entra = (primo) => {
        lati().forEach((lato) => muovi(lato, [{ opacity: 0, transform: verso ? `translateX(${verso * 46}px)` : "scale(.97)" }, {}], verso ? 300 : 380));
        if (primo) saleInFila(tutti(".rv-giu > *, .rv-film"));
    };
    const ricorda = (tasto) => {
        const come = tasto?.dataset.decidi;
        verso = come === "prima" ? -1 : 1;
        if (come !== "approva" && come !== "rifiuta") return;
        const foto = uno(".rivedi-lato[data-lato='dopo'] img") || uno(".rivedi-lato img");
        if (!foto?.naturalWidth) return;
        const posto = foto.getBoundingClientRect();
        const mini = uno("[data-rv-striscia] [aria-current] img");
        decisa = { src: mini?.src || foto.src, posto, come, k: quale(), quando: performance.now() };
    };
    document.addEventListener("click", (evento) => {
        const tasto = evento.target.closest("[data-decidi]");
        if (tasto) ricorda(tasto);
        const mini = evento.target.closest("[data-rv-striscia] > button");
        if (mini) verso = tutti("[data-rv-striscia] > button").indexOf(mini) < quale() ? -1 : 1;
        const modo = evento.target.closest("[data-modo]");
        if (!modo) return;
        const prima = lati().map((lato) => [lato, lato.getBoundingClientRect()]);
        requestAnimationFrame(() => prima.forEach(([lato, posto]) => daAltrove(lato, posto, CAMBIO)));
    }, true);
    document.addEventListener("revisione-decide", ({ detail }) => ricorda({ dataset: { decidi: detail } }));
    document.addEventListener("revisione-arriva", () => {
        entra(false);
        const mia = decisa;
        decisa = null;
        if (!mia || performance.now() - mia.quando > 6000) return;
        const tasto = tutti("[data-rv-striscia] > button")[mia.k];
        const meta = tasto?.getBoundingClientRect();
        if (!meta?.width) return;
        const x = Math.max(8, Math.min(innerWidth - 60, meta.left));
        fantasma(mia.src, mia.posto, [{ transformOrigin: "0 0" }, {
            transformOrigin: "0 0", opacity: .7, filter: mia.come === "rifiuta" ? "grayscale(1)" : "none",
            transform: `translate(${x - mia.posto.left}px, ${meta.top - mia.posto.top}px) scale(${meta.width / mia.posto.width}, ${meta.height / mia.posto.height})`,
        }], 420);
        muovi(uno("i", tasto), [{ transform: "scale(0)" }, {}], 340, 360, MOLLA);
    });
    verso = null;
    entra(true);
    saleInFila(tutti(".rv-vuoto, .rv-decise > *"));
}

function gliScatti() {
    const pagina = uno(".pagina-aggiungi");
    const arrivi = new Map();
    saleInFila(tutti(".an-titolo, .an-sotto-titolo, .ag-importa > *, .ag-tessera, .ag-vuoto > *, .an-prima", pagina).filter(siVede));
    tutti(".an-ventaglio img", pagina).forEach((foto, k) => muovi(foto, [{ transform: "none", opacity: 0 }, {}], 680, 160 + k * 55, MOLLA));
    const nuova = uno(".ag-tessera.nuova", pagina);
    if (nuova) muovi(nuova, [{ opacity: 0, transform: "scale(.8)" }, {}], 420, 120, MOLLA);
    const grosso = uno(".ag-grosso", pagina);
    if (pagina.dataset.momento === "finita" && grosso) {
        muovi(grosso, [{ transform: "scale(.8)", opacity: 0 }, {}], 560, 0, MOLLA);
        rolla(grosso, null, 700);
    }
    tutti("#conto-scatti, #conto-live, #conto-gia, #conto-saltati, #percento-importazione").forEach((numero) => {
        arrivi.set(numero, numero.textContent);
        new MutationObserver(() => {
            if (arrivi.get(numero) === numero.textContent) return;
            arrivi.set(numero, numero.textContent);
            if (!numero.getAnimations().length) muovi(numero, [{ translate: "0 -4px" }, { translate: "0 0" }], 180);
        }).observe(numero, { childList: true, characterData: true, subtree: true });
    });
    const mosaico = document.getElementById("mosaico");
    if (mosaico) {
        new MutationObserver((cambi) => {
            const nate = cambi.flatMap((cambio) => [...cambio.addedNodes]);
            nate.slice(-24).forEach((foto, k) => muovi(foto, pagina.dataset.momento === "finita"
                ? [{ opacity: 0, transform: "translateY(24px) scale(.9)" }, {}] : [{ opacity: 0, transform: "translateY(-26px) scale(.8)" }, {}], 560, k * 40));
        }).observe(mosaico, { childList: true });
    }
    document.addEventListener("submit", (evento) => {
        const modulo = evento.target;
        const togli = /\/cartella\/(\d+)\/(togli|annulla)$/.exec(modulo.getAttribute("action") || "");
        if (togli) {
            muovi(uno(`.ag-tessera[data-cartella="${togli[1]}"]`), [{}, { opacity: 0, transform: "scale(.8) translateY(20px)" }], 200, 0, undefined, "forwards");
            return;
        }
        if (!modulo.matches('[action$="/importazione/parti"], [data-conta]')) return;
        tutti(".an-ventaglio img", pagina).forEach((foto, k) => {
            const posto = foto.getBoundingClientRect();
            fantasma(foto.src, posto, [{}, { opacity: 0, transform: `translate(${-posto.left * .3}px, 160px) scale(.7)` }], 620, k * 26);
            foto.style.visibility = "hidden";
        });
    });
    const storico = document.getElementById("an-storico");
    if (storico) {
        new MutationObserver(() => {
            if (!storico.open) return;
            tutti("h3, li, tr, details, .ag-e", storico).filter(siVede).slice(0, 20)
                .forEach((voce, k) => muovi(voce, [{ opacity: 0, transform: "translateX(36px)" }, {}], 360, 120 + k * 45));
        }).observe(storico, { attributeFilter: ["open"] });
    }
}

function lIntelligenza() {
    const anello = uno(".in-anello");
    const quanto = uno("[data-in-quanto]");
    const carte = tutti(".ia-carta");
    const onda = (quante = 1) => {
        if (!movimentoAcceso()) return;
        for (let k = 0; k < quante; k += 1) {
            const giro = document.createElement("i");
            giro.className = "in-onda";
            anello.append(giro);
            via(giro, [{ opacity: .55, scale: .95 }, { opacity: 0, scale: 1.16 }], 760, undefined, k * 170);
        }
    };
    tutti(".in-fatto", anello).forEach((arco, k) => muovi(arco, [{ strokeDasharray: "0 100" }, { strokeDasharray: arco.getAttribute("stroke-dasharray") }], 900, 160 + k * 90));
    muovi(uno(".in-foto", anello), [{ opacity: 0, transform: "scale(1.08)" }, {}], 520);
    saleInFila([...tutti(".in-centro > :not(.in-anello)"), ...carte, ...tutti(".in-sotto")].filter(siVede));
    let numero = quanto.textContent;
    let mio = true;
    rolla(quanto, null, 900);
    setTimeout(() => { mio = false; numero = quanto.textContent; }, 940);
    new MutationObserver(() => {
        if (mio || quanto.textContent === numero) return;
        const da = numero;
        numero = quanto.textContent;
        mio = true;
        rolla(quanto, da, 420);
        setTimeout(() => { mio = false; numero = quanto.textContent; }, 460);
    }).observe(quanto, { childList: true, characterData: true, subtree: true });
    const posti = new Map();
    const guarda = () => carte.forEach((carta) => posti.set(carta, carta.getBoundingClientRect().top));
    guarda();
    document.addEventListener("pointerdown", guarda, true);
    document.addEventListener("keydown", guarda, true);
    carte.forEach((carta) => new MutationObserver((cambi) => {
        const eraAperta = / aperta( |$)/.test(` ${cambi[0].oldValue || ""}`);
        const aperta = carta.classList.contains("aperta");
        if (aperta === eraAperta) return;
        if (aperta) {
            muovi(uno(".ia-icona svg", carta), [{ scale: .5 }, { scale: 1 }], 420, 0, MOLLA);
            onda();
        }
        requestAnimationFrame(() => carte.forEach((altra) => {
            const passo = posti.get(altra) - altra.getBoundingClientRect().top;
            if (Math.abs(passo) > 1) muovi(altra, [{ translate: `0 ${passo}px` }, { translate: "0 0" }], 340);
            posti.set(altra, altra.getBoundingClientRect().top);
        }));
    }).observe(carta, { attributeFilter: ["class"], attributeOldValue: true }));
    tutti(".ia-casella, [data-scelta]").forEach((casella) => casella.addEventListener("change", () => onda(casella.checked ? 1 : 0)));
}

document.addEventListener("pointermove", (evento) => {
    const foto = evento.target.closest?.(".ag-mosaico img, .in-anello");
    if (!foto) return;
    const posto = foto.getBoundingClientRect();
    foto.style.setProperty("--mx", `${(.5 - (evento.clientX - posto.left) / posto.width) * 8}px`);
    foto.style.setProperty("--my", `${(.5 - (evento.clientY - posto.top) / posto.height) * 8}px`);
}, { passive: true });

if (uno(".pagina-rivedi")) laRevisione();
else if (uno(".pagina-miglioramento") && uno("#qualita [data-voti]")) ilMiglioramento();
else if (uno(".pagina-aggiungi")) gliScatti();
else if (uno(".in-anello") && uno("[data-in-quanto]")) lIntelligenza();
