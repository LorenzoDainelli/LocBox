const QUANTI_ERRORI = 50;
const errori = [];
const tasto = document.querySelector('header.alta a[href="/impostazioni"]');
let occupato = false;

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
        riquadro.remove();
        removeEventListener("pointerdown", via);
        removeEventListener("keydown", via);
    };
    addEventListener("pointerdown", via);
    addEventListener("keydown", via);
}

function paginaAperta() {
    const albero = document.getElementById("velo-albero");
    return albero && !albero.hidden ? "/albero" : location.pathname;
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
    const preso = manda("/api/dettagli-tecnici", corpo).then((esito) => esito.testo);
    try {
        if (await copiaNegliAppunti(preso)) avviso("Copiati!", { sotto: "Dettagli tecnici di questa pagina", id: "tecnici-copiati" });
        else aMano(await preso, seleziona);
    } catch (errore) {
        avviso(errore.message || "Non sono riuscito a preparare i dettagli tecnici.", { id: "tecnici-copiati" });
    } finally {
        occupato = false;
    }
}

tasto?.addEventListener("contextmenu", (evento) => {
    evento.preventDefault();
    copia();
});
