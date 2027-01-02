from __future__ import annotations

import time

from fastapi import APIRouter, Form, Request, Response
from fastapi.responses import RedirectResponse

from officina import avvisi, registro
from officina.archivio import accesso
from officina.web import (
    blocco,
    coda_ritocco,
    in_corso,
    in_disparte,
    lavori,
    proposte_a_parte,
    prova_sul_video,
    snap,
    sosta,
)
from officina.web import miglioramento as miglioramento_web
from officina.web import sincronia as sincronia_web
from officina.web import telefono as telefono_web
from officina.web.strade import base, comune, importazione

strada = APIRouter()


@strada.post("/ambito/{zona}")
def scegli_l_ambito(zona: str, gruppo: str = Form(""), dove: str = Form("")):
    from officina.importazione import gruppi

    if zona not in gruppi.ZONE:
        return RedirectResponse("/", status_code=303)
    gruppo_id = int(gruppo) if gruppo.isdecimal() else None
    with accesso.aperto().scrittura() as connessione:
        gruppi.ricorda(connessione, zona, gruppo_id)
    return RedirectResponse(base.torna_a(dove, "/"), status_code=303)


def _tutti_i_lavori() -> list:
    fuori = [comune.lavoro_impronte_passata, comune.lavoro_modelli, comune.lavoro_volti,
             comune.lavoro_corpi, comune.lavoro_chi_e,
             comune.lavoro_parole, comune.lavoro_riferimento, comune.lavoro_raccolta,
             comune.lavoro_copia_video, comune.lavoro_doppioni, comune.lavoro_raddrizza,
             comune.lavoro_date, comune.lavoro_macchine, comune.lavoro_fps,
             telefono_web.in_corso.lavoro, sincronia_web.in_corso.lavoro,
             comune.lavoro_qualita, comune.lavoro_copie_piccole, comune.lavoro_ia, snap.lavoro]
    ritocchi = coda_ritocco.il_lavoro()
    if ritocchi is not None:
        fuori.append(ritocchi)
    return fuori


_DOVE_SI_GUARDA = {
    "le impronte": "/intelligenza", "i modelli": "/impostazioni#salute", "i volti": "/intelligenza",
    "i corpi": "/intelligenza", "chi è senza volto": "/intelligenza", "l'intelligenza artificiale": "/intelligenza",
    "i doppioni": "/doppioni", "il travaso": "/telefono", "la sincronizzazione": "/sincronia",
    "le scritte nelle foto": "/intelligenza", "le facce insegnate": "/persone",
    "le foto raccolte in un posto solo": "/importazione", "la copia del video": "/miglioramento",
    "il controllo degli scatti": "/miglioramento#qualita", "ritocchi": "/ritocco",
    "le copie piccole dei video": "/stato", "gli snap di Snapchat": "/snap",
}


_NOMI_BELLI = {"ritocchi": "Ritocco", "importazione": "L'aggiunta delle foto", "ritocco": "Ritocca", "miglioramento": "Miglioramento",
               "gara_video": "La gara di «Togli»",
               "modelli_togli": "I modelli per «Togli»", "stampa_veloce": "Le foto a parte",
               "le copie piccole dei video": "Anteprime dei video"}


def _nome_bello(cosa: str) -> str:
    if cosa in _NOMI_BELLI:
        return _NOMI_BELLI[cosa]
    return (cosa[0].upper() + cosa[1:]) if cosa else cosa


IN_ATTESA = "in attesa della scheda"


@strada.post("/api/sei-qui")
def sei_qui(richiesta: Request):
    blocco.guardia.usato_adesso(blocco.chi_e(richiesta))
    return Response(status_code=204)


@strada.get("/api/avvisi")
def api_avvisi(dopo: int = 0):
    ultimo, nuovi = avvisi.dopo(dopo)
    return {"ultimo": ultimo, "giro": avvisi.GIRO,
            "avvisi": [{"numero": uno["numero"], "titolo": _nome_bello(uno["cosa"]),
                        "testo": (f"Si è fermato: {uno['guasto']}" if uno["guasto"]
                                  else f"Ha finito, dopo {uno['minuti']} minuti.")}
                       for uno in nuovi]}


def _a_parole(un_lavoro, numeri: dict) -> str:
    if numeri.get("in_attesa_della_scheda"):
        return IN_ATTESA
    if un_lavoro is comune.lavoro_copie_piccole and numeri.get("da_scaricare"):
        return f"{numeri['scaricati']} di {numeri['da_scaricare']}"
    return ""


@strada.get("/api/in-corso")
def api_in_corso():
    fuori: list[dict] = []
    if comune.lavoro is not None and comune.lavoro.sta_lavorando:
        stato = importazione.motore_attuale().stato()
        fuori.append({"nome": "Aggiungo le foto", "dove": "/importazione",
                      "percento": int(stato.percentuale or 0),
                      "detto": f"{stato.fatti} di {stato.totale}" if stato.totale else ""})
    nella_fila = ()
    if comune.lavoro_ia.sta_lavorando:
        nella_fila = (comune.lavoro_impronte_passata, comune.lavoro_volti,
                      comune.lavoro_corpi, comune.lavoro_parole)
    altrove = (comune.lavoro_ia, coda_ritocco.il_lavoro(), *nella_fila)
    for un_lavoro in _tutti_i_lavori():
        if not un_lavoro.sta_lavorando or un_lavoro in altrove:
            continue
        numeri = un_lavoro.numeri
        fuori.append({"nome": _nome_bello(un_lavoro.cosa),
                      "dove": _DOVE_SI_GUARDA.get(un_lavoro.cosa, "/impostazioni#dettagli"),
                      "percento": numeri.get("percento"),
                      "detto": _a_parole(un_lavoro, numeri),
                      "scheda": lavori.turno.chi is un_lavoro,
                      "aspetta": bool(numeri.get("in_attesa_della_scheda"))})
    return {"lavori": in_corso.in_ordine([*fuori, *in_corso.lunghi(comune.lavoro_ia)])}


def lavori_in_corso() -> list[str]:
    nomi = [un_lavoro.cosa for un_lavoro in _tutti_i_lavori()
            if un_lavoro.sta_lavorando
            and un_lavoro not in (comune.lavoro_ia, comune.lavoro_copie_piccole)]
    if comune.lavoro is not None and comune.lavoro.sta_lavorando:
        nomi.insert(0, "l'importazione")
    return nomi


def si_spostano_i_file() -> bool:
    return any(un_lavoro.sta_lavorando for un_lavoro in (
        comune.lavoro_raccolta, comune.lavoro_copia_video, comune.lavoro_raddrizza,
        telefono_web.in_corso.lavoro, sincronia_web.in_corso.lavoro))


def disco_occupato() -> bool:
    if lavori_in_corso():
        return True
    if comune.lavoro_ia is not None and comune.lavoro_ia.sta_lavorando:
        return True
    miglioratore = getattr(miglioramento_web, "_miglioratore", None)
    return miglioratore is not None and miglioratore.lavoro.sta_lavorando


def _prova(guaio: str, fai, *argomenti) -> None:
    try:
        fai(*argomenti)
    except Exception as guasto:
        registro.errore(guaio, **registro.dove_si_e_rotto(guasto))


def _chiudi_la_porta() -> None:
    porta = base.la_porta()
    if porta.chiusura is None:
        porta.chiudi()


def ferma_tutto(entro: float = 5.0) -> None:
    from officina.impronte import rifacimento

    rifacimento.del_programma.smetti()
    proposte_a_parte.ferma()
    sosta.per_la_copia.smetti(entro)
    _prova("chiusura.prova_non_fermata", prova_sul_video.ferma_alla_chiusura, entro)
    for basta in (comune.raddrizza_basta, comune.date_basta, comune.macchine_basta,
                  comune.fps_basta, comune.ferma_la_qualita):
        basta.set()
    _prova("chiusura.porta_non_chiusa", _chiudi_la_porta)
    comune.fila_ia["fermata"] = True
    _prova("chiusura.ritocco_non_fermato", coda_ritocco.ferma)
    in_disparte.ferma_tutti()
    snap.ferma()
    for passata in (comune.coda_impronte, comune.passata_volti, comune.passata_corpi,
                    comune.passata_parole, comune.passata_doppioni):
        if passata is not None:
            _prova("chiusura.passata_non_fermata", passata.ferma)
    _prova("chiusura.travaso_non_fermato", telefono_web.in_corso.ferma)
    scadenza = time.monotonic() + entro
    if comune.lavoro is not None:
        _prova("chiusura.importazione_non_fermata", comune.lavoro.ferma, 0)
        if comune.lavoro._filo is not None:
            comune.lavoro._filo.join(timeout=max(0.0, scadenza - time.monotonic()))
    for un_lavoro in _tutti_i_lavori():
        un_lavoro.aspetta_che_finisca(max(0.0, scadenza - time.monotonic()))
    in_disparte.chiudi(max(0.0, scadenza - time.monotonic()))
