import { movimentoAcceso } from "./comune.js";
import { CAMBIO, ESCE, INSIEME, MOLLA, muovi, sale, via } from "./moti.js";

const PRIMA = "vivi.barra";
const DALLO_SCATTO = "vivi.scatto";
const VALE_PER = 4000;
const nome = document.querySelector("#al-lancia > b");
const posto = document.getElementById("al-posto");

function leggi(chiave) {
    try {
        const dato = JSON.parse(sessionStorage.getItem(chiave) || "null");
        sessionStorage.removeItem(chiave);
        return dato && Date.now() - dato.quando < VALE_PER ? dato : null;
    } catch (errore) {
        return null;
    }
}

function scrivi(chiave, dato) {
    try { sessionStorage.setItem(chiave, JSON.stringify({ ...dato, quando: Date.now() })); } catch (errore) { return; }
}

const vocineDi = (riga) => [...riga.querySelectorAll(":scope > .ba-t")].filter((voce) => voce.offsetWidth);
const chiaveDi = (voce) => voce.dataset.gruppo || voce.id || voce.textContent.trim();
const righeAnimate = () => [...posto.querySelectorAll("[data-barra-animata]")].filter((riga) => riga.offsetWidth);

function fotografa() {
    scrivi(PRIMA, {
        dove: location.pathname, nome: nome.textContent,
        voci: righeAnimate().slice(0, 1).flatMap((riga) => vocineDi(riga).map((voce) => [chiaveDi(voce), voce.getBoundingClientRect().left, voce.matches(".su")])),
    });
}

function cambiaNome(era) {
    if (!era || era === nome.textContent || !movimentoAcceso()) return;
    const vecchio = document.createElement("b");
    vecchio.className = "al-prima";
    vecchio.setAttribute("aria-hidden", "true");
    vecchio.textContent = era;
    nome.after(vecchio);
    muovi(nome, [{ transform: "translateY(90%)", opacity: 0 }, {}], CAMBIO, 0, INSIEME);
    via(vecchio, [{}, { transform: "translateY(-90%)", opacity: 0 }], CAMBIO, INSIEME);
}

function scorronoLeVoci(era) {
    const prima = new Map(era.voci.map(([chiave, sinistra, accesa]) => [chiave, { sinistra, accesa }]));
    if (!prima.size) return;
    righeAnimate().slice(0, 1).flatMap(vocineDi).forEach((voce) => {
        const vecchia = prima.get(chiaveDi(voce));
        if (!vecchia) {
            muovi(voce, [{ opacity: 0, transform: "scale(.7)" }, {}], 320, 0, MOLLA);
            return;
        }
        const passo = vecchia.sinistra - voce.getBoundingClientRect().left;
        if (Math.abs(passo) > 1) muovi(voce, [{ translate: `${passo}px 0` }, { translate: "0 0" }], CAMBIO, 0, INSIEME);
        else if (voce.matches(".su") && !vecchia.accesa) muovi(voce, [{ scale: .92 }, { scale: 1 }], 320, 0, MOLLA);
    });
}

function entraLaBarra(era) {
    if (era && era.dove === location.pathname) {
        scorronoLeVoci(era);
        return;
    }
    const riga = [...posto.children].find((cosa) => cosa.offsetWidth && !cosa.matches(".al-palco"));
    if (!riga) return;
    const parti = [...riga.children].flatMap((cosa) => (cosa.matches("[data-barra-animata]") ? vocineDi(cosa) : [cosa])).filter((cosa) => cosa.offsetWidth);
    parti.slice(0, 24).forEach((cosa, k) => muovi(cosa, [{ opacity: 0, translate: "0 16px" }, { opacity: 1, translate: "0 0" }], CAMBIO, 40 + Math.min(k, 10) * 28));
}

function siAprono() {
    document.addEventListener("toggle", (evento) => {
        const tendina = evento.target;
        if (!tendina.matches?.("details.tendina-filtro") || !tendina.open) return;
        const dentro = tendina.querySelector(".tendina-dentro");
        [...dentro.querySelectorAll(".voce-filtro, .ga-voce, .periodo-mese, h3, .campo, footer")]
            .filter((voce) => voce.offsetWidth).slice(0, 40).forEach((voce, k) => sale(voce, Math.min(k, 14)));
    }, true);
    document.querySelectorAll("[data-menu-altro]").forEach((menu) => {
        new MutationObserver(() => {
            if (menu.hidden) return;
            [...menu.querySelectorAll(".ga-voce")].forEach((voce, k) => sale(voce, k));
        }).observe(menu, { attributeFilter: ["hidden"] });
    });
}

function siPreme() {
    let tiene = null;
    let blocca = false;
    const lascia = () => {
        if (!tiene) return;
        const { barra, attesa } = tiene;
        tiene = null;
        clearTimeout(attesa);
        const ora = getComputedStyle(barra.firstChild).transform;
        barra.firstChild.getAnimations().forEach((moto) => moto.cancel());
        const moto = muovi(barra.firstChild, [{ transform: ora }, { transform: "scaleX(0)" }], 180, 0, ESCE, "forwards");
        if (moto) moto.finished.then(() => barra.remove(), () => barra.remove());
        else barra.remove();
    };
    posto.addEventListener("pointerdown", (evento) => {
        blocca = false;
        lascia();
        const riassunto = evento.target.closest(".ga-filtri .tendina-filtro > summary");
        if (!riassunto || evento.button || riassunto.parentElement.open) return;
        const barra = document.createElement("span");
        barra.className = "al-tiene";
        barra.append(document.createElement("i"));
        riassunto.append(barra);
        muovi(barra.firstChild, [{ transform: "scaleX(0)" }, { transform: "none" }], 300, 0, "linear", "both");
        const mio = { barra };
        mio.attesa = setTimeout(() => {
            if (tiene !== mio) return;
            tiene = null;
            blocca = true;
            riassunto.parentElement.open = true;
            muovi(riassunto, [{ transform: "scale(1)" }, { transform: "scale(1.08)" }, { transform: "scale(1)" }], 320, 0, MOLLA);
            via(barra, [{}, { opacity: 0 }], 320);
        }, 300);
        tiene = mio;
    });
    for (const quando of ["pointerup", "pointercancel"]) document.addEventListener(quando, lascia);
    posto.addEventListener("click", (evento) => {
        if (!blocca) return;
        blocca = false;
        if (evento.target.closest(".tendina-filtro > summary")) evento.preventDefault();
    }, true);
}

function loScatto() {
    const lastra = document.getElementById("lastra-principale");
    const scatto = /^\/scatto\/(\d+)/.exec(location.pathname);
    if (!lastra || !scatto) return;
    const mini = /^\/immagine\/(\d+)/.exec(lastra.getAttribute("src") || "");
    window.addEventListener("pagehide", () => {
        const dove = lastra.getBoundingClientRect();
        if (!mini || !dove.width) return;
        scrivi(DALLO_SCATTO, { scatto: scatto[1], file: mini[1], dove: [dove.left, dove.top, dove.width, dove.height] });
    });
}

function tornaNellaCella() {
    const era = document.querySelector(".galleria-larga .griglia") && leggi(DALLO_SCATTO);
    if (!era || !movimentoAcceso()) return;
    const fine = performance.now() + 700;
    const [x, y, larga, alta] = era.dove;
    const velo = document.createElement("div");
    velo.className = "ga-velo-dallo-scatto";
    const foto = new Image();
    foto.src = `/miniatura/${era.file}`;
    foto.alt = "";
    foto.className = "ga-dallo-scatto";
    foto.style.cssText = `left:${x}px;top:${y}px;width:${larga}px;height:${alta}px`;
    document.body.append(velo, foto);
    const cerca = () => {
        document.querySelectorAll(".scheda.in-onda").forEach((altra) => altra.classList.remove("in-onda"));
        const cella = document.querySelector(`.scheda[data-id="${era.scatto}"] .immagine`);
        const meta = cella?.getBoundingClientRect();
        const arrivata = meta?.width && meta.bottom > 60 && meta.top < innerHeight;
        if (!arrivata && performance.now() < fine) {
            requestAnimationFrame(cerca);
            return;
        }
        via(velo, [{}, { opacity: 0 }], 320);
        if (!arrivata) {
            via(foto, [{}, { opacity: 0 }], 180);
            return;
        }
        cella.style.visibility = "hidden";
        cella.closest(".scheda").classList.remove("in-onda");
        via(foto, [{}, { transform: `translate(${meta.left - x}px, ${meta.top - y}px) scale(${meta.width / larga}, ${meta.height / alta})` }], 320)
            .then(() => { cella.style.visibility = ""; });
    };
    requestAnimationFrame(() => requestAnimationFrame(cerca));
}

if (nome && posto) {
    const era = leggi(PRIMA);
    cambiaNome(era?.nome);
    entraLaBarra(era);
    siAprono();
    siPreme();
    loScatto();
    tornaNellaCella();
    window.addEventListener("pagehide", fotografa);
}
