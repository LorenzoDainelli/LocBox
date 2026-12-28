import { INSIEME, MOLLA, esceUnaCopia, muovi, sale, saleInFila } from "./moti.js";

const GRUPPI = [
    ["rovinate", "Copie rovinate", "Quello sano ce l'hai già."],
    ["rotti", "Rotti", "Se hai la copia intera, scegli il file giusto."],
    ["mancano", "File non trovati", "Sul disco non ci sono."],
    ["vuoti", "Niente da guardare", "Si aprono, ma non ne esce niente."],
    ["aprono", "Adesso si aprono", "Al prossimo giro hanno l'impronta."],
];
const scatti = document.getElementById("pm-scatti");

function nuovo(nome, classe, testo) {
    const fatto = document.createElement(nome);
    if (classe) fatto.className = classe;
    if (testo != null) fatto.textContent = testo;
    if (nome === "button") fatto.type = "button";
    return fatto;
}

function foto(riga) {
    const cornice = nuovo("span", "mn-foto");
    if (!riga.dataset.pmFile) return cornice;
    const immagine = nuovo("img");
    immagine.src = `/miniatura/${riga.dataset.pmFile}`;
    immagine.alt = "";
    immagine.loading = "lazy";
    immagine.addEventListener("error", () => immagine.remove());
    cornice.append(immagine);
    return cornice;
}

const GIU = [{}, { opacity: 0, transform: "translateY(100%)" }];

function chiudiIPannelli() {
    document.querySelectorAll(".mn-su:not(.esce-una-copia)").forEach((aperto) => {
        esceUnaCopia(aperto, [{}, { opacity: 0, transform: "translateY(-10px)" }], 200);
        aperto.classList.remove("mn-su");
    });
}

function apriPannello(quale) {
    const pannello = document.getElementById(quale);
    const chiuso = !pannello.classList.contains("mn-su");
    chiudiIPannelli();
    pannello.classList.toggle("mn-su", chiuso);
    if (chiuso) saleInFila(pannello.children);
}

document.addEventListener("click", (evento) => {
    const tasto = evento.target.closest("[data-mn-apri]");
    if (tasto) apriPannello(tasto.dataset.mnApri);
    else if (!evento.target.closest(".mn-su")) chiudiIPannelli();
});

function iMucchi() {
    const elenco = scatti.querySelector(".dc-file");
    const righe = [...elenco.children];
    const scelti = new Set();
    let mostrato = "";
    let sola = null;
    let gruppo = GRUPPI.map(([chiave]) => chiave).find((chiave) => righe.some((riga) => riga.dataset.pmGruppo === chiave));
    const mucchi = nuovo("nav", "mn-mucchi");
    mucchi.setAttribute("aria-label", "Mucchi");
    const testa = nuovo("header", "mn-cap");
    const barra = nuovo("div", "mn-barra");
    barra.hidden = true;
    const nelGruppo = () => righe.filter((riga) => riga.dataset.pmGruppo === gruppo);
    const siToglie = (riga) => riga.querySelector("[data-pm-via]") && !riga.matches(".pm-tolto, .pm-sistemato");

    function disegna() {
        const cambiato = gruppo !== mostrato;
        mostrato = gruppo;
        const eraSola = sola;
        sola = scelti.size === 1 ? [...scelti][0] : null;
        if (eraSola && eraSola !== sola) esceUnaCopia(eraSola.querySelector(".mn-dettagli"), GIU, 220, INSIEME);
        if (!barra.hidden && scelti.size < 2) esceUnaCopia(barra, GIU, 220, INSIEME);
        for (const tasto of mucchi.children) tasto.setAttribute("aria-pressed", String(tasto.dataset.gruppo === gruppo));
        const [, titolo, sotto] = GRUPPI.find(([chiave]) => chiave === gruppo);
        const libere = nelGruppo().filter(siToglie);
        testa.replaceChildren(nuovo("h2", "", titolo), nuovo("p", "", sotto), nuovo("span"));
        if (libere.length > 1) {
            const tutti = nuovo("button", "tasto-linea", scelti.size === libere.length ? "Nessuno" : `Scegli tutti e ${libere.length}`);
            tutti.addEventListener("click", () => {
                const pieno = scelti.size === libere.length;
                scelti.clear();
                if (!pieno) libere.forEach((riga) => scelti.add(riga));
                disegna();
            });
            testa.append(tutti);
        }
        for (const riga of righe) {
            riga.hidden = riga.dataset.pmGruppo !== gruppo;
            const scelto = scelti.has(riga);
            riga.classList.toggle("mn-scelto", scelto);
            riga.classList.toggle("mn-solo", scelto && scelti.size === 1);
            riga.querySelector(".mn-t").setAttribute("aria-pressed", String(scelto));
        }
        barra.hidden = scelti.size < 2;
        scatti.classList.toggle("mn-con-barra", scelti.size > 0);
        if (scelti.size > 1) chiedi();
        if (!cambiato) return;
        saleInFila(testa.children);
        nelGruppo().slice(0, 30).forEach((riga, k) => muovi(riga.querySelector(".mn-t"), [{ opacity: 0, transform: "translateY(12px) scale(.96)" }, {}], 340, Math.min(k, 18) * 26));
    }

    function chiedi() {
        const daTogliere = [...scelti].filter(siToglie);
        const togli = nuovo("button", "tasto-comando", `Togli ${daTogliere.length} dal programma`);
        const lascia = nuovo("button", "tasto-linea", "Lascia");
        lascia.addEventListener("click", () => { scelti.clear(); disegna(); });
        togli.addEventListener("click", () => conferma(daTogliere));
        togli.disabled = !daTogliere.length;
        barra.replaceChildren(nuovo("b", "", `${scelti.size} scelti`), togli, lascia);
    }

    function conferma(daTogliere) {
        const si = nuovo("button", "tasto-comando pericolo", "Sì, toglili");
        const no = nuovo("button", "tasto-linea", "No");
        no.addEventListener("click", chiedi);
        si.addEventListener("click", async () => {
            si.disabled = no.disabled = true;
            let fatti = 0;
            for (const riga of daTogliere) {
                barra.firstChild.textContent = `Tolgo ${++fatti} di ${daTogliere.length}…`;
                await riga.querySelector("[data-pm-via]").togli("");
            }
            const rimasti = daTogliere.filter((riga) => !riga.matches(".pm-tolto, .pm-sistemato"));
            scelti.clear();
            rimasti.forEach((riga) => scelti.add(riga));
            disegna();
            if (rimasti.length) return;
            barra.hidden = false;
            scatti.classList.add("mn-con-barra");
            barra.replaceChildren(nuovo("b", "", "Fatto. I file sul disco sono rimasti dov'erano."));
        });
        barra.replaceChildren(nuovo("b", "", `Tolgo ${daTogliere.length} scatti dal programma? I file sul disco restano dove sono, e si possono rimettere.`), si, no);
        [...barra.children].forEach((cosa) => sale(cosa));
        no.focus();
    }

    for (const riga of righe) {
        const dettagli = nuovo("div", "mn-dettagli");
        dettagli.append(...riga.childNodes);
        const tessera = nuovo("button", "mn-t");
        tessera.append(foto(riga), nuovo("b", "", dettagli.querySelector(".nome-di-file").textContent));
        tessera.addEventListener("click", () => {
            if (scelti.has(riga)) scelti.delete(riga); else scelti.add(riga);
            disegna();
        });
        riga.append(tessera, dettagli);
        new MutationObserver(() => { 
            const fatto = riga.matches(".pm-tolto, .pm-sistemato");
            if (fatto === tessera.classList.contains("mn-fatto")) return;
            tessera.classList.toggle("mn-fatto", fatto);
            muovi(tessera, fatto ? [{ opacity: 1, transform: "none" }, { transform: "scale(.7)", offset: .5 }, {}] : [{ opacity: .4, transform: "scale(.7)" }, {}], 420, 0, fatto ? INSIEME : MOLLA);
         }).observe(riga, { attributes: true, attributeFilter: ["class"] });
    }
    for (const [chiave, titolo] of GRUPPI) {
        const dentro = righe.filter((riga) => riga.dataset.pmGruppo === chiave);
        if (!dentro.length) continue;
        const tasto = nuovo("button");
        tasto.dataset.gruppo = chiave;
        const pila = nuovo("span", "mn-pila");
        pila.append(...dentro.slice(0, 3).reverse().map(foto));
        tasto.append(pila, nuovo("b", "", titolo), nuovo("em", "", dentro.length));
        tasto.addEventListener("click", () => { gruppo = chiave; scelti.clear(); disegna(); });
        mucchi.append(tasto);
    }
    document.addEventListener("keydown", (evento) => {
        if (evento.key !== "Escape") return;
        scelti.clear();
        disegna();
    });
    scatti.prepend(mucchi, testa);
    scatti.append(barra);
    scatti.classList.add("mn-pronti");
    disegna();
    [...mucchi.children].forEach((tasto, k) => {
        sale(tasto, k);
        tasto.querySelectorAll(".mn-foto").forEach((una, i) => muovi(una, [{ opacity: 0, scale: ".6" }, {}], 420, 60 + k * 28 + i * 40, MOLLA));
    });
}

if (scatti) iMucchi();
