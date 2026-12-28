import { mandaModulo, qualcosaSopraLaPagina, scattiAParole, siStaScrivendo } from "./comune.js";
import { e as tastoDi } from "./tasti.js";

const DETTO = "locbox-disfa";
const QUI = location.pathname;
const zona = QUI === "/" || QUI.startsWith("/scatto/") ? "galleria"
    : /^\/persone(\/|$)/.test(QUI) ? "persone"
        : /^\/luoghi(\/|$)/.test(QUI) ? "luoghi" : "";
let occupato = false;

async function di(testo) {
    const { avviso } = await import("./movimenti.js");
    avviso(testo, { id: "disfa-detto" });
}

function racconta(esito, verbo) {
    const quanti = esito.quanti > 1 ? ` · ${scattiAParole(esito.quanti)}` : "";
    return `${verbo}${quanti}${esito.rimasti ? ", tranne quello che nel frattempo è cambiato" : ""}`;
}

async function porta(indietro) {
    if (occupato) return;
    occupato = true;
    try {
        const esito = await mandaModulo(indietro ? "/api/annulla" : "/api/rifai", { zona });
        if (!esito.fatto) {
            di(esito.rimasti ? "Nel frattempo è cambiato: resta com'è"
                : indietro ? "Niente da annullare" : "Niente da rifare");
            return;
        }
        const testo = racconta(esito, indietro ? "Annullato" : "Rifatto");
        if (document.querySelector(".lv-pagina")) {
            document.dispatchEvent(new CustomEvent("luoghi-cambiati"));
            di(testo);
            return;
        }
        try { sessionStorage.setItem(DETTO, testo); } catch (errore) { di(testo); }
        location.reload();
    } catch (errore) {
        di(errore.message);
    } finally {
        occupato = false;
    }
}

if (zona) {
    let detto = null;
    try {
        detto = sessionStorage.getItem(DETTO);
        sessionStorage.removeItem(DETTO);
    } catch (errore) { detto = null; }
    if (detto) di(detto);
    document.addEventListener("keydown", (evento) => {
        if (evento.defaultPrevented || siStaScrivendo(evento.target) || qualcosaSopraLaPagina()) return;
        const indietro = tastoDi(evento, "ovunque.annulla");
        if (!indietro && !tastoDi(evento, "ovunque.rifai")) return;
        if (document.querySelector("dialog[open]")) return;
        evento.preventDefault();
        if (!evento.repeat) porta(indietro);
    });
}
