import { mandaModulo, movimentoAcceso } from "./comune.js";
import { MOLLA, muovi, scuoti } from "./moti.js";
import { ARANCIO, adatta, codiceDi, colore, daLab, dove, punto, rgb, treColori } from "./tinta.js";

const pronti = () => [["Pesca", null], ["Miele", 75], ["Lime", 118], ["Menta", 155], ["Acqua", 195], ["Cielo", 238], ["Lilla", 285], ["Orchidea", 322], ["Rosa", 0]]
    .map(([nome, tinta]) => [nome, tinta === null ? ARANCIO : colore(tinta, 0.85, 0.35)]);
const NOMI = ["--tinta-chiara", "--tinta-scura", "--tinta-scritta"];
const SPUNTA = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.500l4.500 4.500L19 7.500"/></svg>';

const zona = document.querySelector("[data-im-colore]");
const pezzo = (quale) => zona.querySelector(quale);
const quadri = new Map();
let scelto = (zona?.dataset.tinta.split(",")[1]) || ARANCIO;
let posto = { tinta: 37.9, forza: 1, chiarezza: 0.3 };
let chiesto = null;
let attesa = 0;

function vesti() {
    const radice = document.documentElement;
    if (scelto === ARANCIO) {
        delete radice.dataset.accento;
        NOMI.forEach((nome) => radice.style.removeProperty(nome));
        return;
    }
    treColori(scelto).forEach((valore, i) => radice.style.setProperty(NOMI[i], valore));
    radice.dataset.accento = "tinta";
}

function salva() {
    clearTimeout(attesa);
    attesa = setTimeout(async () => {
        try {
            await mandaModulo("/api/aspetto", { chiave: "tinta", valore: scelto === ARANCIO ? "nessuna" : treColori(scelto).join(",") });
        } catch (errore) {
            pezzo("[data-im-detto]").textContent = errore.message;
        }
    }, 250);
}

function dipingi(tela, chiave, valori) {
    if (tela.dataset.chiave === chiave) return;
    tela.dataset.chiave = chiave;
    const foglio = tela.getContext("2d");
    let dati = quadri.get(chiave);
    if (!dati) {
        dati = foglio.createImageData(tela.width, tela.height);
        let i = 0;
        for (let y = 0; y < tela.height; y += 1) {
            for (let x = 0; x < tela.width; x += 1) {
                const [r, g, b] = daLab(...punto(...valori(x / (tela.width - 1), y / Math.max(1, tela.height - 1))));
                dati.data.set([r, g, b, 255], i);
                i += 4;
            }
        }
        if (tela.height > 1) quadri.set(chiave, dati);
    }
    foglio.putImageData(dati, 0, 0);
}

function mostra(piano = false) {
    const quadro = pezzo("[data-im-quadro]");
    const chiaro = pezzo("[data-im-chiaro]");
    const { tinta, forza, chiarezza } = posto;
    quadro.style.setProperty("--x", ((tinta + 380) % 360) / 3.6);
    quadro.style.setProperty("--y", (1 - forza) * 100);
    quadro.setAttribute("aria-valuenow", Math.round(tinta));
    quadro.setAttribute("aria-valuetext", `${scelto}, tinta ${Math.round(tinta)}, intensità ${Math.round(forza * 100)} su 100`);
    chiaro.style.setProperty("--x", chiarezza * 100);
    chiaro.setAttribute("aria-valuenow", Math.round(chiarezza * 100));
    const passo = Math.round(chiarezza * 50) / 50;
    dipingi(pezzo(".im-quadro canvas"), `quadro ${passo}`, (x, y) => [x * 360 - 20, 1 - y, passo]);
    dipingi(pezzo(".im-chiaro canvas"), `chiaro ${tinta.toFixed(1)} ${forza.toFixed(3)}`, (x) => [tinta, forza, x]);
    const numeri = rgb(chiesto || scelto);
    zona.querySelectorAll("[data-im-codice]").forEach((campo) => {
        if (campo === document.activeElement) return;
        if (campo.dataset.imCodice === "hex") campo.value = chiesto || scelto;
        else if (piano) conta(campo, numeri[campo.dataset.imCodice]);
        else {
            cancelAnimationFrame(inMoto.get(campo));
            campo.value = numeri[campo.dataset.imCodice];
        }
    });
    zona.querySelectorAll(".im-tinte button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.colore === scelto)));
    const detto = pezzo("[data-im-detto]");
    const era = detto.textContent;
    detto.textContent = chiesto && chiesto !== scelto ? `Hai scritto ${chiesto}. Uso ${scelto}, il più vicino che si legge bene.` : "";
    if (!era && detto.textContent) muovi(detto, [{ opacity: 0, transform: "translateY(6px)" }, {}], 260);
}

let siTinge = 0;

function tinge() {
    const radice = document.documentElement;
    clearTimeout(siTinge);
    radice.classList.toggle("im-tinge", movimentoAcceso());
    siTinge = setTimeout(() => radice.classList.remove("im-tinge"), 520);
}

function usa(codice, scrittoAMano = null) {
    scelto = codice;
    chiesto = scrittoAMano;
    const nuovo = dove(codice);
    posto = { ...nuovo, tinta: nuovo.tinta ?? posto.tinta };
    tinge();
    vesti();
    zona.querySelectorAll("canvas:not(.im-velo)").forEach(sfuma);
    mostra(true);
    salva();
}

function sposta(cambia) {
    posto = { ...posto, ...cambia };
    chiesto = null;
    scelto = colore(posto.tinta, posto.forza, posto.chiarezza);
    vesti();
    mostra();
}

const inMoto = new WeakMap();

function conta(campo, fine) {
    const da = Number(campo.value);
    cancelAnimationFrame(inMoto.get(campo));
    if (!movimentoAcceso() || campo.value === "" || Number.isNaN(da) || da === fine) {
        campo.value = fine;
        return;
    }
    const inizio = performance.now();
    const passo = (ora) => {
        if (campo === document.activeElement) return;
        const quota = Math.min(1, Math.max(0, ora - inizio) / 360);
        campo.value = Math.round(da + (fine - da) * (1 - (1 - quota) ** 3));
        if (quota < 1) inMoto.set(campo, requestAnimationFrame(passo));
    };
    inMoto.set(campo, requestAnimationFrame(passo));
}

function sfuma(tela) {
    if (!movimentoAcceso() || !tela.offsetWidth) return;
    const velo = document.createElement("canvas");
    velo.width = tela.width;
    velo.height = tela.height;
    velo.getContext("2d").drawImage(tela, 0, 0);
    velo.className = "im-velo";
    tela.parentElement.querySelector(".im-velo")?.remove();
    tela.after(velo);
    muovi(velo, [{ opacity: 1 }, { opacity: 0 }], 360, 0, "linear", "forwards").finished.catch(() => {}).then(() => velo.remove());
}

const fra1 = (x) => Math.max(0, Math.min(1, x));

function trascina(riga, metti) {
    riga.addEventListener("pointerdown", (evento) => {
        if (evento.button) return;
        evento.preventDefault();
        riga.setPointerCapture(evento.pointerId);
        riga.querySelector("button").focus({ preventScroll: true });
        const forma = riga.getBoundingClientRect();
        let ultimo = evento;
        let prossimo = 0;
        const scrivi = () => {
            prossimo = 0;
            metti(fra1((ultimo.clientX - forma.left) / forma.width), fra1((ultimo.clientY - forma.top) / forma.height));
        };
        const muovi = (e) => {
            riga.classList.add("im-tira");
            ultimo = e;
            prossimo ||= requestAnimationFrame(scrivi);
        };
        const lascia = () => {
            cancelAnimationFrame(prossimo);
            scrivi();
            riga.classList.remove("im-tira");
            riga.removeEventListener("pointermove", muovi);
            riga.removeEventListener("pointerup", lascia);
            riga.removeEventListener("pointercancel", lascia);
            salva();
        };
        scrivi();
        riga.addEventListener("pointermove", muovi);
        riga.addEventListener("pointerup", lascia);
        riga.addEventListener("pointercancel", lascia);
    });
}

function leggiIlCampo(campo) {
    if (campo.dataset.imCodice === "hex") {
        const testo = campo.value.trim().replace(/^#?/, "#");
        return /^#[0-9a-f]{6}$/i.test(testo) ? testo.toUpperCase() : null;
    }
    const tre = [0, 1, 2].map((i) => pezzo(`[data-im-codice="${i}"]`).value.trim());
    return tre.every((v) => /^\d{1,3}$/.test(v) && Number(v) <= 255) ? codiceDi(tre.map(Number)) : null;
}

function prepara() {
    pronti().forEach(([nome, valore]) => {
        const tasto = document.createElement("button");
        tasto.type = "button";
        tasto.dataset.colore = valore;
        tasto.setAttribute("aria-label", nome);
        tasto.style.setProperty("--t", valore);
        tasto.innerHTML = SPUNTA;
        tasto.addEventListener("click", () => {
            muovi(tasto, [{ scale: "1" }, { scale: ".86", offset: .35 }, { scale: "1" }], 240, 0, "ease-out", "none");
            usa(valore);
        });
        pezzo(".im-tinte").append(tasto);
    });
    const partenza = dove(scelto);
    posto = { ...partenza, tinta: partenza.tinta ?? posto.tinta };
    trascina(pezzo(".im-quadro"), (x, y) => sposta({ tinta: x * 359.9 - 20, forza: 1 - y }));
    trascina(pezzo(".im-chiaro"), (x) => sposta({ chiarezza: x }));
    zona.addEventListener("keydown", (evento) => {
        const verso = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[evento.key];
        if (!verso || !evento.target.matches(".im-punto")) return;
        evento.preventDefault();
        const quanto = evento.shiftKey ? 5 : 1;
        if (evento.target.matches("[data-im-quadro]")) {
            sposta({ tinta: (posto.tinta + verso[0] * 2 * quanto + 360) % 360, forza: fra1(posto.forza + verso[1] * 0.02 * quanto) });
        } else {
            sposta({ chiarezza: fra1(posto.chiarezza + (verso[0] + verso[1]) * 0.02 * quanto) });
        }
        salva();
    });
    zona.querySelectorAll("[data-im-codice]").forEach((campo) => {
        campo.addEventListener("input", () => {
            const codice = leggiIlCampo(campo);
            campo.toggleAttribute("aria-invalid", !codice);
            if (codice) usa(adatta(codice), codice);
        });
        campo.addEventListener("blur", () => {
            if (campo.hasAttribute("aria-invalid")) scuoti(campo);
            campo.removeAttribute("aria-invalid");
            mostra();
        });
    });
    mostra();
    zona.querySelectorAll(".im-tinte button").forEach((tinta, k) => muovi(tinta, [{ opacity: 0, scale: ".3" }, {}], 420, 60 + k * 26, MOLLA));
    zona.querySelectorAll(".im-punto").forEach((segno, k) => muovi(segno, [{ scale: "0" }, { scale: "1" }], 420, 220 + k * 80, MOLLA));
}

if (zona) {
    new IntersectionObserver((visti, occhio) => {
        if (!visti.some((visto) => visto.isIntersecting)) return;
        occhio.disconnect();
        requestAnimationFrame(() => setTimeout(prepara));
    }, { rootMargin: "400px" }).observe(zona);
}
