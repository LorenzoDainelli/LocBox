import { durata, quando } from "./avanzamento.js";
import { NOMI, NOMI_MISURE, chiaveDi, comeVa, elemento, percento, siPuoScegliere } from "./prova_sul_video.js";
import { lasciaIlPosto, leggiINumeri, voto } from "./prove_vive.js";

const $ = (id) => document.getElementById(id);
let stato = null, scelto = null, disegnato = null, verso = "misure", gruppo = "totale", modo = null, firma = "", guardato = null;

const nomeDi = (voce) => voce.nome || (voce.oggetto ? "Oggetto" : "Nodo");
const numeriDi = (dati, come = "imparato") => ((dati.conti || {})[gruppo] || {})[come];

function modi(voce, quale = verso) {
    const tutti = Object.entries((voce.esito || {})[quale] || {});
    if (!tutti.length) return [];
    const nomi = quale === "misure" ? NOMI_MISURE : NOMI;
    const prima = quale === "misure" ? (voce.esito.misure.due_lati || voce.esito.misure.futuro) : tutti[0][1];
    const righe = tutti.map(([chiave, dati]) => [chiave, nomi[chiave] || chiave, numeriDi(dati)]);
    const uniche = righe.filter(([, nome]) => !nome.includes(", contro "));
    righe.splice(0, righe.length, ...uniche);
    if (prima) righe.unshift(["oggi", "Come oggi", numeriDi(prima, "parola")]);
    return righe.filter(([, , numeri]) => numeri && numeri.iou != null);
}

function ilMigliore(righe) {
    return righe.reduce((meglio, riga) => !meglio || riga[2].iou > meglio[2].iou ? riga : meglio, null);
}

function tasto(classe, premuto, fai) {
    const fatto = elemento("button", null, classe);
    fatto.type = "button";
    fatto.setAttribute("aria-pressed", String(premuto));
    fatto.addEventListener("click", fai);
    return fatto;
}

function iVideo() {
    $("bn-video").replaceChildren(...stato.voci.map((voce) => {
        const righe = modi(voce);
        const meglio = ilMigliore(righe);
        const riga = tasto("bn-voce", chiaveDi(voce) === scelto, () => { scelto = chiaveDi(voce); modo = null; disegna(); });
        const foto = elemento("img");
        foto.src = `/miniatura/${voce.file_id}`;
        foto.alt = "";
        const testo = elemento("span");
        testo.append(elemento("b", nomeDi(voce)), elemento("small", meglio && righe[0][0] === "oggi" ? `Video ${voce.numero}, oggi ${percento(righe[0][2].iou)}` : `Video ${voce.numero}, ${voce.quante} sagome`));
        riga.append(foto, testo, elemento("em", meglio ? percento(meglio[2].iou) : ""));
        return riga;
    }));
}

function iModi(righe, attivo) {
    const oggi = righe.find(([chiave]) => chiave === "oggi");
    $("bn-elenco").replaceChildren(...righe.map(([chiave, nome, numeri]) => {
        const riga = tasto("bn-modo", chiave === attivo[0], () => { modo = chiave; disegna(); });
        const piu = oggi && chiave !== "oggi" ? Math.round(numeri.iou * 100) - Math.round(oggi[2].iou * 100) : null;
        riga.dataset.iou = numeri.iou;
        riga.append(elemento("span", nome), elemento("small", piu == null ? "" : piu > 0 ? `+${piu}` : String(piu)), elemento("em", percento(numeri.iou)));
        return riga;
    }));
}

function disegna() {
    $("bn-scena").hidden = !stato.voci.length;
    $("bn-dettagli").classList.toggle("bn-solo", !stato.voci.length);
    if (!stato.voci.length) { $("bn-dettagli").open = true; return; }
    const prima = leggiINumeri();
    const voce = stato.voci.find((v) => chiaveDi(v) === scelto) || stato.voci.find((v) => v.esito) || stato.voci[0];
    scelto = chiaveDi(voce);
    iVideo();
    const righe = modi(voce);
    const attivo = righe.find(([chiave]) => chiave === modo) || ilMigliore(righe);
    const oggi = righe.find(([chiave]) => chiave === "oggi");
    const dove = `/fotogramma/${voce.file_id}`;
    if (!$("bn-foto").src.endsWith(dove)) $("bn-foto").src = dove;
    $("bn-voto").textContent = attivo ? percento(attivo[2].iou) : nomeDi(voce);
    $("bn-oggi").textContent = attivo && oggi && attivo !== oggi ? `oggi ${percento(oggi[2].iou)}` : "";
    const numeri = attivo && attivo[2];
    $("bn-numeri").replaceChildren(...(numeri ? [["Di troppo", percento(numeri.troppo)], ["Manca", percento(numeri.manca)],
        ["Persi", `${numeri.persi} di ${numeri.con}`], ["Inventati", `${numeri.inventati} di ${numeri.senza}`]] : []).map(([nome, valore]) => {
        const pezzo = elemento("div");
        pezzo.append(elemento("dt", nome), elemento("dd", valore));
        return pezzo;
    }));
    $("bn-quadro").classList.toggle("lavora", Boolean(inProva) && scelto === inProva);
    $("bn-come").textContent = scelto === inProva ? "" : voce.esito && siPuoScegliere(voce) && !stato.coda.guasti[scelto] ? (attivo ? "" : "Con queste scelte non ci sono numeri.") : comeVa(voce);
    $("bn-rifai").textContent = voce.esito ? "Rifai la prova" : "Prova questo video";
    $("bn-rifai").hidden = !siPuoScegliere(voce);
    const mancano = stato.voci.filter((v) => !v.esito && siPuoScegliere(v));
    $("bn-tutti").hidden = !mancano.length || (mancano.length === 1 && mancano[0] === voce);
    $("bn-tutti").textContent = mancano.length === 1 ? "Prova quello che manca" : `Prova i ${mancano.length} che mancano`;
    iModi(righe, attivo || []);
    for (const [dove2, valore] of [["bn-verso", verso], ["bn-gruppo", gruppo]]) {
        $(dove2).querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(Object.values(b.dataset)[0] === valore)));
    }
    lasciaIlPosto(disegnato === null ? "entra" : disegnato === scelto ? "stesso" : "altro", prima);
    disegnato = scelto;
}

function guardaIlModo(evento) {
    if (evento.pointerType !== "mouse" || !stato?.voci.length) return;
    const sopra = evento.type === "pointermove" && evento.target.closest(".bn-modo");
    const quale = sopra || $("bn-elenco").querySelector('[aria-pressed="true"]');
    if (!quale || quale === guardato) return;
    guardato = quale;
    voto($("bn-voto"), percento(Number(quale.dataset.iou)));
}

$("bn-elenco").addEventListener("pointermove", guardaIlModo);
$("bn-elenco").addEventListener("pointerleave", guardaIlModo);

const inCoda = (voci) => document.dispatchEvent(new CustomEvent("prova-in-coda", { detail: voci.map((v) => ({ file_id: v.file_id, chiave: v.chiave })) }));

$("bn-verso").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { verso = b.dataset.verso; modo = null; disegna(); } });
$("bn-gruppo").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { gruppo = b.dataset.gruppo; disegna(); } });
$("bn-rifai").addEventListener("click", () => inCoda(stato.voci.filter((v) => chiaveDi(v) === scelto)));
$("bn-tutti").addEventListener("click", () => inCoda(stato.voci.filter((v) => !v.esito && siPuoScegliere(v))));
let inProva = null;

function ilLavoro() {
    const lavora = Boolean(stato.sta_lavorando);
    const chiave = lavora ? stato.coda.adesso : null;
    const voce = chiave && stato.voci.find((v) => chiaveDi(v) === chiave);
    if (chiave && chiave !== inProva) { scelto = chiave; modo = null; firma = ""; }
    inProva = chiave;
    const quanto = Math.max(0, Math.min(99, Math.floor(Number(stato.tutto) || 0)));
    $("bn-lavoro").classList.toggle("lavora", lavora);
    for (const quale of ["bn-quanto", "bn-cosa", "bn-fine", "bn-barra"]) $(quale).hidden = !lavora;
    if (!lavora) return;
    $("bn-quanto").textContent = `${quanto}%`;
    $("bn-barra").style.setProperty("--fatto", quanto);
    $("bn-quadro").style.setProperty("--fatto", quanto);
    $("bn-cosa").textContent = [voce && `Video ${voce.numero}, ${nomeDi(voce)}`, stato.dove].filter(Boolean).join(" · ") || "Preparo la prova";
    const tante = stato.coda.totale > 1;
    $("bn-fine").textContent = [
        stato.in_pausa ? "In pausa" : stato.manca == null ? "Calcolo il tempo…" : `Finisce ${quando(stato.manca)} (circa ${durata(stato.manca)})`,
        tante && `prova ${stato.coda.numero} di ${stato.coda.totale}`,
        tante && stato.coda.manca != null && `tutta la coda finisce ${quando(stato.coda.manca)}`,
    ].filter(Boolean).join(" · ");
}

document.addEventListener("prova-sul-video", (evento) => {
    stato = evento.detail;
    ilLavoro();
    const adesso = JSON.stringify([stato.voci, stato.coda.adesso, stato.coda.attesa, stato.coda.ferme, stato.coda.guasti]);
    if (adesso === firma) return;
    firma = adesso;
    disegna();
});
