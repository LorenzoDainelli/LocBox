from __future__ import annotations

import re

from officina.archivio import accesso
from officina.errori import ErroreOfficina
from officina.programma.aggiornamenti import versione_attuale
from officina.web import tempi

QUANTE_RICHIESTE = 400
_CHIAVE = re.compile(r"^[a-z0-9_]{1,40}$")
_ERRORE = re.compile(r"^[A-Za-z]{1,40}( · [a-z0-9_]{1,60}\.js · riga \d{1,7})?$")

CONTI = {
    "/": (("scatti", "SELECT count(*) FROM scatti"),
          ("file", "SELECT count(*) FROM file_media"),
          ("scatti con etichette", "SELECT count(DISTINCT scatto_id) FROM etichette")),
    "/persone": (("persone", "SELECT count(*) FROM persone"),
                 ("volti", "SELECT count(*) FROM volti"),
                 ("volti senza persona", "SELECT count(*) FROM volti WHERE persona_id IS NULL")),
    "/luoghi": (("luoghi", "SELECT count(*) FROM luoghi"),
                ("scatti senza coordinate",
                 "SELECT count(*) FROM scatti WHERE latitudine IS NULL")),
}
CONTI["/scatto/{scatto_id}"] = CONTI["/"]
CONTI["/officina"] = CONTI["/"]
CONTI["/persone/{persona_id}"] = CONTI["/persone"]


def _strade() -> list:
    from officina.web import server

    return [strada for strada in server.tutte_le_strade() if hasattr(strada, "path_regex")]


def modello_di(indirizzo: str, metodo: str = "GET", strade: list | None = None) -> str:
    for strada in _strade() if strade is None else strade:
        if metodo in (strada.methods or ()) and strada.path_regex.match(indirizzo):
            return strada.path
    return "altro"


def _passi(voci, davanti: str) -> list[str]:
    from officina.web.strade.intelligenza import PASSI_DEI_CORPI

    return [f"{davanti}passo.{voce['nome']}: {int(voce.get('fatti') or 0)} di {int(voce.get('totale') or 0)}"
            + (" · adesso" if voce.get("adesso") else "")
            for voce in voci if isinstance(voce, dict) and voce.get("nome") in PASSI_DEI_CORPI]


def solo_numeri(dati, davanti: str = "") -> list[str]:
    righe = []
    for chiave, valore in dati.items():
        if not isinstance(chiave, str) or not _CHIAVE.match(chiave):
            continue
        nome = f"{davanti}{chiave}"
        if isinstance(valore, bool):
            righe.append(f"{nome}: {'sì' if valore else 'no'}")
        elif isinstance(valore, (int, float)):
            righe.append(f"{nome}: {valore:g}" if isinstance(valore, float) else f"{nome}: {valore}")
        elif isinstance(valore, dict):
            righe += solo_numeri(valore, f"{nome}.")
        elif isinstance(valore, (list, tuple)):
            righe.append(f"{nome}: {len(valore)} voci")
            righe += _passi(valore, davanti)
        elif chiave == "guasto":
            righe.append(f"{nome}: {'sì' if valore else 'no'}")
    return righe


def _conti(pagina: str) -> str:
    with accesso.aperto().lettura() as connessione:
        return "\n".join(f"{nome}: {connessione.execute(domanda).fetchone()[0]}"
                         for nome, domanda in CONTI[pagina])


def _prova_sul_video() -> str:
    from officina.web.strade import prova_sul_video

    return prova_sul_video._dettagli()["testo"]


def _tempi() -> str:
    return tempi.resoconto(versione_attuale())


def _confronto() -> str:
    from officina.web.strade import confronto_pezzi

    return confronto_pezzi._resoconto()["testo"]


def _gara_motori() -> str:
    from officina.web.strade import gara_motori

    return gara_motori._resoconto()["testo"]


def _gara_oggetti() -> str:
    from officina.web.strade import gara_oggetti

    return gara_oggetti._dettagli()["testo"]


def _oggetti_imparati() -> str:
    from officina.web.strade import oggetti_imparati

    return oggetti_imparati._dettagli()["testo"]


def _miglioramento() -> str:
    from officina.web.strade import miglioramento

    return miglioramento._resoconto()["testo"]


def _albero() -> str:
    from officina.web.strade import albero

    return albero.albero_forma()["testo"]


def _perche_mancano() -> str:
    from officina.impronte import perche

    return perche.guarda(accesso.aperto())["testo"]


def _intelligenza() -> str:
    from officina.web.strade import intelligenza

    archivio = accesso.aperto()
    return "\n".join([*solo_numeri(intelligenza.come_va_la_fila_ia()),
                      *solo_numeri(intelligenza.quanti_mancano_ia(archivio), "mancano."),
                      *(f"{lavoro}: {frase}" for lavoro, frase in intelligenza._tempi(archivio).items()
                        if frase), *_tempi_dei_lavori(archivio), *_sul_posto(), *_fermata()])


def _tempi_dei_lavori(archivio) -> list[str]:
    from officina.corpi import motore as corpi_motore
    from officina.corpi import oggetti, parti
    from officina.volti import motore as volti_motore

    righe = []
    for nome, motore in (("corpi", corpi_motore), ("volti", volti_motore),
                         ("parti del corpo", parti), ("oggetti", oggetti)):
        sue = motore.tempi_in_dettaglio(archivio.dove.modelli)
        if sue:
            righe += ["", f"tempi · {nome}", *sue]
    return righe


def _sul_posto() -> list[str]:
    from officina.web import in_disparte

    adesso = dict(in_disparte.sul_posto)
    if not adesso:
        return []
    return ["", f"adesso · nessun numero cambia da {adesso.get('fermo_da', 0)} secondi",
            *(f"  {filo}" for filo in adesso.get("fili", []))]


def _fermata() -> list[str]:
    from officina.web import in_disparte

    ultima = in_disparte.ultima_fermata
    if not ultima:
        return []
    a_forza = "sì" if ultima.get("a_forza") else "no"
    return [f"ultima fermata: chiusa per forza {a_forza} · passo {ultima.get('passo') or '?'}",
            *(f"  {filo}" for filo in ultima.get("fili", []))]


def _importazione() -> str:
    from officina.web.strade import importazione

    return "\n".join(solo_numeri(importazione.api_importazione()))


def _snap() -> str:
    from officina.web import snap

    return snap.dettagli(accesso.aperto())


def _confronto_snap() -> str:
    from officina.web import confronto_snap

    return confronto_snap.dettagli(accesso.aperto())


def _stampa() -> str:
    from officina.web.strade import stampa

    return "\n".join(solo_numeri(stampa._stato()))


def _dispositivi() -> str:
    from officina.web import sincronia, telefono

    righe = [*solo_numeri(telefono.in_corso.come_va(), "telefono."),
             *solo_numeri(sincronia.in_corso.come_va(), "portatile.")]
    cavo = telefono.in_corso.dettagli_per_claude()
    return "\n".join([*righe, *(["", cavo] if cavo else [])])


FONTI = {
    "/prova-sul-video": (_prova_sul_video,),
    "/banco-prove": (_tempi,),
    "/banco-prove#gare": (_confronto, _gara_motori, _gara_oggetti, _oggetti_imparati),
    "/confronto-pezzi": (_confronto,),
    "/gara-motori": (_gara_motori,),
    "/gara-oggetti": (_gara_oggetti,),
    "/prova-oggetti-imparati": (_oggetti_imparati,),
    "/miglioramento": (_miglioramento,),
    "/albero": (_albero,),
    "/intelligenza/perche-mancano": (_perche_mancano,),
    "/intelligenza": (_intelligenza,),
    "/miglioramento/rivedi": (_miglioramento,),
    "/importazione": (_importazione,),
    "/snap": (_snap, _confronto_snap),
    "/stampa": (_stampa,),
    "/fuori": (_dispositivi,),
}


def _sicura(fonte) -> str:
    try:
        return fonte()
    except ErroreOfficina as guasto:
        return f"non disponibile: {guasto.codice}"
    except Exception as guasto:
        return f"non disponibile: {type(guasto).__name__}"


def resoconto(pagina: str, parte: str = "", richieste=(), errori=(), finestra=(0, 0, 1.0)) -> str:
    strade = _strade()
    modello = modello_di(pagina, strade=strade)
    if modello == "/banco-prove" and parte == "gare":
        modello = "/banco-prove#gare"
    larga, alta, scala = finestra
    righe = [f"dettagli tecnici · {modello} · {versione_attuale()}",
             f"finestra {int(larga)}x{int(alta)} · scala {float(scala):g}"]
    fonti = list(FONTI.get(modello, ()))
    if modello in CONTI:
        fonti.append(lambda: _conti(modello))
    for fonte in fonti:
        righe += ["", _sicura(fonte)]
    if modello != "/banco-prove":
        usate = {f"GET {modello_di(uno, strade=strade)}" for uno in richieste[:QUANTE_RICHIESTE]}
        usate |= {f"GET {modello.split('#')[0]}"}
        righe += ["", *tempi.di_queste(usate - {"GET altro"})]
    buoni = [uno for uno in errori if _ERRORE.match(uno)][:20]
    righe += ["", f"errori nella pagina: {len(errori)}", *buoni]
    return "\n".join(righe)
