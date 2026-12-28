const QUANTI_ERRORI = 50;
const errori = [];
const tasto = document.querySelector('header.alta a[href="/impostazioni"]');
let occupato = false;
let fine = 0;

const FATTO = '<svg class="icona" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path pathLength="24" d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
const voce = document.createElement("div");
voce.className = "solo-lettori";
voce.setAttribute("role", "status");
voce.style.top = "0";
document.body.append(voce);

function copiati() {
    if (!tasto.querySelector(".al-copiati")) {
        const segno = document.createElement("span");
        segno.className = "al-copiati";
        segno.setAttribute("aria-hidden", "true");
        segno.innerHTML = FATTO;
        tasto.append(segno);
        void segno.offsetWidth;
    }
    tasto.classList.add("copiato");
    voce.textContent = "Dettagli tecnici copiati";
    clearTimeout(fine);
    fine = setTimeout(() => {
        tasto.classList.remove("copiato");
        voce.textContent = "";
    }, 3000);
}

function segna(guasto, file, riga) {
    if (errori.length >= QUANTI_ERRORI) return;
    const nome = guasto?.name || "Errore";
    const dove = /([a-z0-9_]+\.js)(?:\?|$)/.exec(file || "");
    errori.push(dove ? `${nome} · ${dove[1]} · riga ${riga || 0}` : nome);
}

addEventListener("error", (evento) => segna(evento.error, evento.filename, evento.lineno));
addEventListener("unhandledrejection", (evento) => segna(evento.reason));

function richieste() {
    const viste = performance.getEntriesByType("resource")
        .map((voce) => new URL(voce.name, location.href))
        .filter((dove) => dove.origin === location.origin && !dove.pathname.startsWith("/statici/"))
        .map((dove) => dove.pathname.slice(0, 300));
    return [...new Set(viste)].slice(-400);
}

function parteAperta() {
    const scelta = document.querySelector('[data-barra-animata] [data-parte][aria-current="page"]');
    return scelta?.dataset.parte || location.hash.slice(1, 41);
}

function aMano(testo, seleziona) {
    document.getElementById("tecnici-a-mano")?.remove();
    const riquadro = document.createElement("div");
    riquadro.id = "tecnici-a-mano";
    riquadro.className = "tecnici-riserva sospesa";
    riquadro.setAttribute("role", "status");
    const detto = document.createElement("p");
    detto.className = "piccolo";
    detto.textContent = "Non sono riuscito a copiare. Il testo è selezionato: premi Ctrl+C.";
    const scritto = document.createElement("pre");
    scritto.className = "tecnici-testo";
    scritto.textContent = testo;
    riquadro.append(detto, scritto);
    document.body.append(riquadro);
    seleziona(scritto);
    const via = (evento) => {
        if (evento.type === "keydown" ? evento.key !== "Escape" : riquadro.contains(evento.target)) return;
        if (evento.type === "keydown") evento.stopImmediatePropagation();
        riquadro.remove();
        removeEventListener("pointerdown", via);
        removeEventListener("keydown", via, true);
    };
    addEventListener("pointerdown", via);
    addEventListener("keydown", via, true);
}

function paginaAperta() {
    const albero = document.getElementById("velo-albero");
    return albero && !albero.hidden ? "/albero" : location.pathname;
}

async function tempiDelPortatile() {
    try {
        const risposta = await fetch("/__schermo/tempi", { headers: { accept: "application/json" }, signal: AbortSignal.timeout(8000) });
        const dati = risposta.ok ? await risposta.json() : {};
        return dati.testo ? `\n\n${dati.testo}` : "\n\nCollegamento col portatile: non usato da qui.";
    } catch (errore) {
        return "\n\nTempi del portatile: non arrivati.";
    }
}

async function copia() {
    if (occupato) return;
    occupato = true;
    const corpo = {
        pagina: paginaAperta(), parte: parteAperta(), richieste: richieste(), errori: [...errori],
        larga: innerWidth, alta: innerHeight, scala: devicePixelRatio,
    };
    const [{ manda }, { copiaNegliAppunti, seleziona }, { avviso }] = await Promise.all([
        import("./comune.js"), import("./appunti.js"), import("./movimenti.js")]);
    const altri = corpo.pagina === "/banco-prove" && corpo.parte === "tempi" ? tempiDelPortatile() : "";
    const preso = manda("/api/dettagli-tecnici", corpo).then(async (esito) => esito.testo + await altri);
    try {
        if (await copiaNegliAppunti(preso)) copiati();
        else aMano(await preso, seleziona);
    } catch (errore) {
        avviso(errore.message || "Non sono riuscito a preparare i dettagli tecnici.", { id: "tecnici-non-pronti" });
    } finally {
        occupato = false;
    }
}

tasto?.addEventListener("contextmenu", (evento) => {
    evento.preventDefault();
    copia();
});
