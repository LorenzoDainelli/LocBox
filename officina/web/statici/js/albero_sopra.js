import { chiedi, siStaScrivendo } from "/statici/js/comune.js";
import { quale, usatoQui } from "/statici/js/tasti.js";

const $ = (nome) => document.getElementById(nome);

const stato = {
    dentro: null,
    caricando: null,
    cambiato: false,
};

document.addEventListener("albero-cambiato", () => { stato.cambiato = true; });

function velo() {
    return $("velo-albero");
}

export function albero_e_aperto() {
    const dove = velo();
    return Boolean(dove) && !dove.hidden;
}

const barra = document.querySelector("header.alta");
const titolo = barra?.querySelector("#al-lancia > b");
const voce = document.querySelector('.al-v[data-apri-albero]');
const accesa = document.querySelector(".al-v.qui");
let diPrima = "";

function misura() {
    const dove = velo();
    dove.style.setProperty("--an-da", `${barra.querySelector("#al-lancia").getBoundingClientRect().right}px`);
    dove.style.setProperty("--an-a", `${innerWidth - barra.querySelector("#apri-lente").getBoundingClientRect().left}px`);
}

function laBarra(sopra) {
    if (!titolo || (sopra && diPrima)) return;
    if (sopra) {
        diPrima = titolo.textContent;
        titolo.textContent = "Albero dei nodi";
        velo().removeAttribute("aria-modal");
        velo().classList.add("sotto-la-barra");
        misura();
    } else if (diPrima) {
        titolo.textContent = diPrima;
        diPrima = "";
    }
    accesa?.classList.toggle("qui", !sopra);
    voce?.classList.toggle("qui", sopra);
}

if (barra) {
    const vede = new ResizeObserver(() => { if (diPrima) misura(); });
    [barra, "#al-lancia", "#apri-lente", "#al-lavori"].forEach((cosa) => vede.observe(typeof cosa === "string" ? barra.querySelector(cosa) : cosa));
}

async function riempi(dove) {
    if (stato.dentro) return;
    if (stato.caricando) return stato.caricando;
    stato.caricando = (async () => {
        const risposta = await fetch("/api/albero/schermata");
        if (!risposta.ok) throw new Error("La mappa non si è aperta.");
        dove.innerHTML = await risposta.text();
        stato.dentro = dove;

        await Promise.all([...dove.querySelectorAll('link[rel="stylesheet"]')].map((foglio) => (foglio.sheet ? null
            : new Promise((fatto) => { foglio.onload = foglio.onerror = fatto; }))));
        if (dove.querySelector(".mappa-nuova")) await import("/statici/js/albero_satelliti.js");
        await import("/statici/js/albero.js");
        await import("/statici/js/albero.js?genere=luoghi&prefisso=luoghi-");
        await import("/statici/js/albero.js?genere=oggetti&prefisso=oggetti-");

        await import("/statici/js/mappa_persone.js");
        const { tastoTecnici } = await import("/statici/js/tasto_tecnici.js");
        if ($("albero-tecnici")) tastoTecnici($("albero-tecnici"), () => chiedi("/api/albero/forma").then((esito) => esito.testo));
        const chiudi = $("chiudi-albero");
        if (chiudi) chiudi.addEventListener("click", chiudi_albero);
        const da = document.querySelector(".voce[aria-current='page'] .voce-nome, .al-v[aria-current='page'] .al-n")?.textContent.trim()
            || document.getElementById("et-pagina") && "Etichetta";
        if (da && $("albero-da")) {
            $("albero-da").textContent = `${da} ›`;
            chiudi?.setAttribute("aria-label", `Indietro a ${da}`);
            chiudi?.setAttribute("title", `Indietro a ${da} (Esc)`);
        }
    })();
    try {
        await stato.caricando;
    } finally {
        stato.caricando = null;
    }
}

const SCHEDE = { "ovunque.albero_cose": "cose", "ovunque.albero_persone": "persone",
    "ovunque.albero_luoghi": "luoghi", "ovunque.albero_oggetti": "oggetti" };

export async function apri_albero(scheda = "cose") {
    const dove = velo();
    if (!dove || albero_e_aperto()) return;
    dove.hidden = false;
    document.body.classList.add("con-albero-sopra");
    laBarra(true);
    let voluta = scheda;
    const segnaLaVoluta = (evento) => {
        const linguetta = evento.target.closest("[role='tab'][id^='scheda-']");
        if (linguetta) voluta = linguetta.id.slice("scheda-".length);
    };
    dove.addEventListener("click", segnaLaVoluta, true);
    try {
        await riempi(dove);
    } catch (errore) {
        dove.hidden = true;
        document.body.classList.remove("con-albero-sopra");
        laBarra(false);

        window.location.href = "/albero?da="
            + (document.body.dataset.dove === "foto" ? "foto" : "officina")
            + (scheda !== "cose" ? `&scheda=${scheda}` : "");
        return;
    } finally {
        dove.removeEventListener("click", segnaLaVoluta, true);
    }

    document.dispatchEvent(new CustomEvent("albero-scheda", { detail: voluta }));
    document.dispatchEvent(new CustomEvent("albero-aperto"));
}

export function chiudi_albero() {
    const dove = velo();
    if (!dove || dove.hidden) return;
    if (stato.cambiato) {
        const chiede = new CustomEvent("albero-cambiato-chiuso", { cancelable: true });
        document.dispatchEvent(chiede);
        if (!chiede.defaultPrevented) {
            window.location.reload();
            return;
        }
        stato.cambiato = false;
    }
    dove.hidden = true;
    document.body.classList.remove("con-albero-sopra");
    laBarra(false);
    document.dispatchEvent(new CustomEvent("albero-chiuso"));
}

document.addEventListener("keydown", (evento) => {
    if (siStaScrivendo(evento.target)) return;
    if (albero_e_aperto()) return;
    const scheda = SCHEDE[quale(evento, Object.keys(SCHEDE))];
    if (!scheda) return;
    if (usatoQui(evento)) return;
    evento.preventDefault();

    evento.stopImmediatePropagation();
    apri_albero(scheda);
});

document.addEventListener("click", (evento) => {
    const chi = evento.target.closest("[data-apri-albero]");
    if (!chi) return;

    if (!velo()) return;
    evento.preventDefault();
    apri_albero(chi.dataset.apriAlbero || "cose");
});

const richiesta = new URLSearchParams(window.location.search);
if (richiesta.get("albero") === "1") {
    const scheda = richiesta.get("scheda");
    apri_albero(["persone", "luoghi", "oggetti"].includes(scheda) ? scheda : "cose");
}
