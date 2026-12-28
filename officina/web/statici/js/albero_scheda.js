import { numeroAParole } from "/statici/js/comune.js";

const DOVE = {
    cose: { cima: "Tutto", galleria: "nodo", detti: { nutrire: "da nutrire", crescita: "in crescita", salute: "in salute" } },
    luoghi: { cima: "Tutti i luoghi", galleria: "luogo", detti: { nutrire: "senza coordinate", crescita: "dal luogo che lo contiene", salute: "con le sue coordinate" } },
    oggetti: { cima: "Tutti gli oggetti", galleria: "oggetto", detti: { nutrire: "senza esempi", crescita: "impara dai tuoi esempi", salute: "cercato con le parole inglesi" } },
};
const LETTERE = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const s = (testo) => String(testo ?? "").replace(/[&<>"']/g, (c) => LETTERE[c]);
const segno = (nome) => document.getElementById(`an-segno-${nome}`).innerHTML;
const voce = (cosa, icona, testo) => `<button class="ga-voce" type="button" role="menuitem" ${cosa}>${segno(icona)}${testo}</button>`;
const numero = (nome, quanto) => `<div><dt>${nome}</dt><dd>${quanto}</dd></div>`;
const nota = (testo) => (testo ? `<p class="as-nota">${testo}</p>` : "");
const interruttore = (cosa, testo, acceso) => `<button class="as-int" type="button" role="switch" aria-checked="${Boolean(acceso)}" ${cosa}><span>${testo}</span><i></i></button>`;
const spazio = (testo, resto) => `<button class="tasto-comando principale" type="button" ${resto}>${testo}</button>`;
const legame = (testo, dove, icona, forte = true) => `<a class="tasto-comando${forte ? " principale" : ""}" href="${dove}">${icona ? segno(icona) : ""}${testo}</a>`;

export function preparaScheda(albero) {
    const { genere, P, nodo, figliDi, stato } = albero, qui = DOVE[genere];
    const pannello = document.getElementById(`${P}pannello`);
    const foto = genere === "oggetti" ? null : (dati) => dati.copertina || dati.ultimi || [];

    pannello.addEventListener("click", (evento) => {
        evento.target.closest("[popover] button")?.closest("[popover]").hidePopover();
    }, true);
    pannello.addEventListener("click", (evento) => {
        const cosa = evento.target.closest("[data-as]");
        if (!cosa) return;
        const id = Number(cosa.dataset.id) || null;
        if (cosa.dataset.as === "lascia") albero.lascia();
        else if (cosa.dataset.as === "dentro") albero.crea(id);
        else if (cosa.dataset.as === "vai") { if (id) albero.scegli(id); else (albero.cima || albero.lascia)(); }
    });
    pannello.addEventListener("beforetoggle", (evento) => {
        if (evento.newState !== "open") return;
        const r = pannello.querySelector(`[popovertarget="${evento.target.id}"]`).getBoundingClientRect();
        evento.target.style.left = `${Math.max(12, r.right - 240)}px`;
        evento.target.style.top = `${r.bottom + 8}px`;
    }, true);

    addEventListener("keydown", (evento) => {
        const aperto = evento.key === "Escape" && pannello.querySelector(":popover-open");
        if (!aperto) return;
        evento.preventDefault();
        evento.stopImmediatePropagation();
        aperto.hidePopover();
    }, true);

    const cammino = (n) => {
        const sopra = [];
        for (let x = n && nodo(n.genitore); x && !sopra.includes(x); x = nodo(x.genitore)) sopra.unshift(x);
        return `<nav class="as-cammino" aria-label="Dove sta">${[`<button type="button" data-as="vai">${qui.cima}</button>`,
            ...sopra.map((x) => `<button type="button" data-as="vai" data-id="${x.id}">${s(x.nome)}</button>`)].join("<i>›</i>")}</nav>`;
    };

    const numeri = (dati, n, sotto) => {
        const quanti = numeroAParole(n?.esempi ?? dati.scatti ?? dati.trovati ?? 0);
        if (genere === "luoghi") {
            const dove = dati.coordinate;
            return `<dl class="as-numeri">${numero("Scatti", quanti)}${numero("Proprio qui", numeroAParole(dati.propri))}${numero("Luoghi dentro", sotto)}</dl>` +
                nota(dove ? `${dove.latitudine.toFixed(3)}, ${dove.longitudine.toFixed(3)}` : "");
        }
        if (genere === "oggetti") {
            return `<dl class="as-numeri">${numero("Trovato in", numeroAParole(dati.trovati))}${numero("Da ripassare", numeroAParole(dati.da_ripassare))}${numero("Oggetti dentro", sotto)}</dl>` +
                nota(dati.parole.length ? `In inglese: ${s(dati.parole.join(", "))}`
                    : dati.cercato_come ? `Si impara dai tuoi esempi fra i «${s(dati.cercato_come)}» trovati.` : "Senza parole inglesi.") +
                nota(dati.nodi.length ? `Aiuta ${dati.nodi.map((x) => `«${s(x.nome)}»`).join(", ")}.` : "");
        }
        const voto = dati.voto, scambio = voto?.confusi?.[0], altro = scambio && stato.nodi.find((x) => x.id === scambio.nodo_id);
        return `<dl class="as-numeri">${numero("Esempi", quanti)}${numero("Ci azzecca", voto?.giudicabile ? `${Math.round(voto.azzecca * 100)}%` : "–")}${numero("Nodi sotto", sotto)}</dl>` +
            (voto?.giudicabile
                ? (scambio ? nota(`Lo scambia spesso con ${altro ? `<button type="button" data-as="vai" data-id="${altro.id}">${s(altro.nome)}</button>` : `«${s(scambio.nome)}»`}`) : "")
                : nota("Servono altri esempi per misurarlo."));
    };

    const tasti = (dati, id) => {
        const galleria = (forte) => legame("Galleria", `/?${qui.galleria}=${id}`, "foto", forte);
        if (genere === "luoghi") return legame("Vedi sulla mappa", `/luoghi/${id}`, "luoghi") + galleria(false);
        if (genere === "oggetti") return spazio(`${segno("matita")}${dati.parole.length ? "Cambia le parole" : "Scrivi le parole"}`, 'data-fa="parole"') + galleria(false);
        return legame("Etichetta scatti", `/officina?nodo=${id}`, "cose") + galleria(false);
    };

    const menu = (dati, id, sotto) => [
        voce(`data-as="dentro" data-id="${id}"`, "piu", `${albero.nuovo} qui dentro`),
        voce('data-fa="rinomina"', "matita", "Rinomina"),
        voce('data-fa="sposta"', "avanti", "Sposta dentro…"),
        sotto ? voce('data-fa="sposta-solo"', "su", "Sposta solo lui…") : "",
        genere === "cose" ? voce('data-fa="unisci"', "unisci", "Unisci a…") + voce('data-fa="copia"', "copia", "Copia in…")
            + voce(`data-fa="${dati.archiviato ? "ripristina" : "archivia"}"`, "archivio", dati.archiviato ? "Ripristina" : "Archivia") : "",
        genere === "luoghi" ? voce('data-fa="coordinate"', "luoghi", dati.coordinate && dati.coordinate.da !== "padre" ? "Cambia le coordinate" : "Scrivi le coordinate") : "",
        genere === "oggetti" ? `<a class="ga-voce" role="menuitem" href="/intelligenza/parti#pdc-oggetti">${segno("cose")}Collega i nodi e ripassa</a>` : "",
        voce('data-fa="cestina"', "cestino", "Metti nel cestino"),
    ].join("");

    function scheda(dati, altro = {}) {
        const id = dati.nodo_id ?? dati.posto_id ?? dati.oggetto_id, n = nodo(id), sotto = dati.figli_sotto || 0;
        const corsia = genere === "cose" ? dati.voto?.corsia || n?.corsia || "nutrire" : dati.corsia;
        const copertine = foto ? foto(dati).slice(0, 5) : [];
        const nomeDelMenu = `${P}as-menu`;
        return (copertine.length ? `<a class="as-copertina" href="/?${qui.galleria}=${id}" aria-label="Apri in Galleria">${
            copertine.map((x) => `<img src="/miniatura/${Number(x.file_id)}" alt="" decoding="async">`).join("")}</a>` : "") +
            `<div class="as-corpo">${cammino(n)}` +
            `<div class="as-testa"><h2><button type="button" data-fa="rinomina">${s(dati.nome)}</button></h2>` +
            `<button class="al-ic" type="button" popovertarget="${nomeDelMenu}" aria-label="Altre azioni">${segno("puntini")}</button>` +
            `<button class="al-ic an-lascia" type="button" data-as="lascia" aria-label="Chiudi">${segno("x")}</button></div>` +
            `<p class="as-stato ${corsia}">${qui.detti[corsia] || ""}${dati.archiviato ? " · archiviato" : ""}</p>` +
            numeri(dati, n, sotto) + (altro.daDove && dati.coordinate?.da !== "padre" ? nota(`Coordinate ${altro.daDove}.`) : "") +
            `<div class="as-tasti">${tasti(dati, id)}</div>` +
            (genere === "cose" && figliDi(id).length ? interruttore('data-fa="scegline-uno"', "Dentro se ne sceglie uno solo", dati.scegline_uno)
                + interruttore('data-fa="da-solo"', "Si può usare anche da solo", dati.da_solo) : "") +
            (altro.stanza || "") + (genere === "cose" ? '<div class="pn-parole"></div>' : "") + "</div>" +
            `<div class="as-menu" id="${nomeDelMenu}" popover role="menu">${menu(dati, id, sotto)}</div>`;
    }

    const frasi = (voci, titolo, aiuto, contro) => `<section class="as-frasi"><h3>${titolo}</h3>${voci.map((f) =>
        `<p><span>${s(f.testo)}</span><button type="button" data-togli-frase="${Number(f.id)}" aria-label="Togli la frase">${segno("x")}</button></p>`).join("")}` +
        `<input data-nuova="${contro}" type="text" maxlength="300" autocomplete="off" placeholder="${aiuto}" aria-label="${titolo}"></section>`;

    function parole(dette, dati) {
        const figli = dette.figli || [];
        return frasi(dette.si, "Come lo riconosci", "Aggiungi una frase", 0) +
            frasi(dette.no, `Non è «${s(dati.nome)}» quando…`, "Aggiungi un'eccezione", 1) +
            (figli.length ? `<section class="as-volte"><label class="as-int"><span>I figli dicono quante volte</span><input type="checkbox" role="switch" data-conta${dette.conta_le_volte ? " checked" : ""}><i></i></label>${
                dette.conta_le_volte ? `<div>${figli.map((f) => `<label><span>${s(f.nome)}</span><input type="text" maxlength="20" autocomplete="off" data-volte="${Number(f.nodo_id)}" value="${s(f.volte)}" placeholder="es. 3 o «2 o più»"></label>`).join("")}</div>` : ""}</section>` : "");
    }

    return genere === "cose" ? { scheda, parole } : { scheda };
}
