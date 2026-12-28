const SEGNI = {
    clic:'<path d="M5 4l5.500 15 2.300-6.200L19 10.500z"/>',
    pennello:'<path d="M19.500 4.500c-4 1.500-8 5-10 8.500l2 2c3.500-2 7-6 8.500-10z"/><path d="M9 14c-3 0-3.500 2.500-5 5.500 3.500.5 7-.5 7-3.500"/>',
    gomma:'<path d="M8.500 19.500l-4-4a1.500 1.500 0 0 1 0-2.200l8.800-8.800a1.500 1.500 0 0 1 2.200 0l4 4a1.500 1.500 0 0 1 0 2.200l-8.800 8.800z"/><path d="M9 9l6 6M8.500 19.500H20"/>',
    contorno:'<path d="M12 5c5 0 8 2.200 8 5.200S16.500 15.500 12 15.500 4 13.400 4 10.200 7 5 12 5z" stroke-dasharray="3 3"/><path d="M8 15c-1.500 1-1 3 .5 3s2 1.500 1 3"/>',
    annulla:'<path d="M8.500 5L4.500 9l4 4"/><path d="M5 9h9a5 5 0 0 1 0 10h-3"/>',
    altro:'<path d="M5.500 12h.01M12 12h.01M18.500 12h.01" stroke-width="3"/>',
    giu:'<path d="M7 10l5 5 5-5"/>',
    via:'<path d="M6 6l12 12M18 6L6 18"/>',
    si:'<path d="M5 12.500l4.500 4.500L19 7.500"/>',
    prima:'<path d="M14.500 6l-6 6 6 6"/>',
    dopo:'<path d="M9.500 6l6 6-6 6"/>',
    segui:'<path d="M4 12h12M12 7l5 5-5 5M20 6v12"/>',
    ferma:'<path d="M8 6v12M16 6v12"/>',
};

const segno = (nome) => `<svg class="sn-i" viewBox="0 0 24 24" aria-hidden="true">${SEGNI[nome]}</svg>`;

function pezzo(classe, ...dentro) {
    const nuovo = document.createElement("div");
    nuovo.className = classe;
    nuovo.append(...dentro.filter(Boolean));
    return nuovo;
}

function tasto(classe, nome, disegno, dove) {
    const nuovo = document.createElement("button");
    nuovo.type = "button";
    nuovo.className = classe;
    nuovo.innerHTML = disegno;
    if (nome) nuovo.setAttribute("aria-label", nome);
    nuovo.setAttribute("aria-expanded", "false");
    nuovo.dataset.snApre = dove;
    return nuovo;
}

function soloIcona(bottone, nome) {
    if (!bottone) return;
    if (!bottone.hasAttribute("aria-label")) bottone.setAttribute("aria-label", bottone.title || bottone.textContent);
    bottone.classList.add("sn-solo");
    bottone.innerHTML = segno(nome);
}

export function siDisegnaSullaFoto() {
    if (!document.querySelector("[data-nuova]")) return false;
    try { return localStorage.getItem("sagome.vista") !== "originale"; } catch { return true; }
}

export function mettiSullaFoto(velo) {
    const c = (quale) => velo.querySelector(quale);
    const scheda = c(".sg-scheda"), sinistra = c(".sg-sinistra"), lato = c(".sg-lato");
    velo.classList.add("sg-sulla-foto");

    const capo = tasto("sn-nome", "", '<i class="sn-tinta" aria-hidden="true"></i>', "nodi");
    const stato = document.createElement("small");
    capo.append(c("#sg-nome"), stato);
    capo.insertAdjacentHTML("beforeend", segno("giu"));
    const scelta = pezzo("sn-menu sn-nodi", c("#sg-elenco").closest(".sg-gruppo"), c("#sg-parole"));
    scelta.dataset.snMenu = "nodi";
    scheda.append(pezzo("sn-capo", capo, scelta), c(".sg-chiudi"));
    c(".sg-chiudi").innerHTML = segno("via");
    c(".sg-chiudi").setAttribute("aria-label", "Chiudi");
    c(".sg-testa").remove();

    const disegno = c("#sg-disegno");
    disegno.querySelectorAll("[data-strumento]").forEach((bottone) => {
        const nome = bottone.firstChild.textContent;
        bottone.setAttribute("aria-label", nome);
        soloIcona(bottone, bottone.dataset.strumento);
    });
    soloIcona(c('[data-sg="annulla"]'), "annulla");
    const altro = pezzo("sn-menu sn-altro", c("#sg-aiuto"), c(".sg-spunta"), c('[data-sg="pulisci"]'), c("#sg-aggiungi"), c("#sg-finito"), c("#sg-togli-tutte"));
    altro.dataset.snMenu = "altro";
    const legenda = c(".sg-legenda");
    if (legenda) altro.append(legenda);
    const apreAltro = tasto("sn-solo", "Altro", segno("altro"), "altro");
    disegno.replaceChildren(c(".sg-strumenti"), c(".sg-misura"), c('[data-sg="annulla"]'));

    const azioni = c("#sg-salva").closest(".sg-fila");
    azioni.prepend(c("#sg-togli"));
    const video = c("#sg-video") || c("#sg-live-foto");
    const passi = pezzo("sn-passi"), voto = pezzo("sn-voto");
    if (video) {
        const riga = video.querySelector(".sg-video-riga");
        const [prima, qui, dopo] = [riga.firstElementChild, riga.querySelector(".sg-qui"), riga.querySelector('[data-sg="dopo"], [data-sg="al-movimento"]')];
        soloIcona(prima, "prima");
        soloIcona(dopo, "dopo");
        passi.append(prima, qui, dopo);
        voto.append(...riga.querySelectorAll(".sg-seguita, #sg-buona, #sg-non-buona, #sg-non-ce"));
        const insieme = c(".sg-insieme");
        if (insieme) voto.append(...insieme.children);
        riga.remove();
        insieme?.remove();
        video.querySelectorAll(".sg-video-riga:not(#sg-riga-guarda)").forEach((vuota) => vuota.remove());
        video.prepend(voto);
        scheda.classList.add("sn-col-tempo");
    }
    sinistra.append(pezzo("sn-barra", passi, pezzo("sn-attrezzi", disegno, pezzo("sn-posto", apreAltro, altro)), azioni));
    scheda.append(c("#sg-stato"));
    lato.remove();

    const riscrivi = () => {
        const attivo = scelta.querySelector(".sg-riga-nodo.attivo");
        if (!attivo) return;
        const testo = attivo.querySelector("[data-sg-stato]")?.textContent || "";
        if (stato.textContent !== testo) stato.textContent = testo;
        capo.style.setProperty("--sg-tinta", attivo.style.getPropertyValue("--sg-tinta"));
        capo.classList.toggle("vuota", testo === "da fare" || testo === "da disegnare");
    };
    const guarda = new MutationObserver(riscrivi);
    guarda.observe(scelta, { childList: true, subtree: true, characterData: true });
    riscrivi();

    const menu = [...velo.querySelectorAll("[data-sn-menu]")];
    const apri = (nome) => {
        menu.forEach((uno) => uno.classList.toggle("aperto", uno.dataset.snMenu === nome));
        velo.querySelectorAll("[data-sn-apre]").forEach((uno) => uno.setAttribute("aria-expanded", String(uno.dataset.snApre === nome)));
    };
    const aperto = () => menu.find((uno) => uno.classList.contains("aperto"));
    velo.addEventListener("click", (evento) => {
        const chiede = evento.target.closest("[data-sn-apre]");
        if (chiede) { apri(chiede.getAttribute("aria-expanded") === "true" ? "" : chiede.dataset.snApre); return; }
        if (evento.target.closest('[data-modo="parole"]')) { apri("nodi"); return; }
        if (evento.target.closest('[data-sg="attiva-nodo"], [data-modo="sagoma"]')) {
            setTimeout(() => apri(velo.hasAttribute("data-parole") ? "nodi" : ""));
            return;
        }
        if (evento.target.closest(".sn-altro button") || (aperto() && evento.target.isConnected && !evento.target.closest(".sn-menu"))) apri("");
    });
    const conEsc = (evento) => {
        if (!velo.isConnected) { window.removeEventListener("keydown", conEsc, true); return; }
        if (evento.key !== "Escape" || !aperto() || velo.querySelector("#sg-sposta:not([hidden])")
            || (velo.hasAttribute("data-parole") && aperto().dataset.snMenu === "nodi")) return;
        evento.preventDefault();
        evento.stopImmediatePropagation();
        apri("");
    };
    window.addEventListener("keydown", conEsc, true);
}
