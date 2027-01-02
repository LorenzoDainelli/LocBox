from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from officina.archivio import accesso
from officina.errori import ErroreOfficina
from officina.immagini import consegna
from officina.snap import esportazione, scelta
from officina.web import confronto_snap, snap
from officina.web.strade import base, comune, importazione

strada = APIRouter()
qui_o_portatile = [Depends(base.solo_qui_o_dal_portatile)]
PRIVATO = {"Cache-Control": "no-store"}
NON_SI_VEDE = "Questo snap non si riesce a mostrare."


@strada.get("/snap", response_class=HTMLResponse)
def pagina(richiesta: Request):
    if not snap.lavoro.sta_lavorando:
        confronto_snap.parti(accesso.aperto())
    return base.pagine.TemplateResponse(richiesta, "snap.html",
                                        base.comune(richiesta, "importazione"))


def riconosciuti(percorso: str) -> list[Path]:
    return esportazione.riconosci(Path(percorso.strip().strip('"')).expanduser())


@strada.post("/snap/prepara", dependencies=qui_o_portatile)
def prepara(percorso: str = Form("")):
    if percorso.strip():
        base.niente_rete_scritta_a_mano(percorso)
        base.cartella_per_intero(percorso)
        strade = riconosciuti(percorso)
        if not strade:
            raise ErroreOfficina(esportazione.NON_E_UN_EXPORT)
        snap.parti(accesso.aperto(), strade)
    else:
        snap.riprendi(accesso.aperto())
    return RedirectResponse("/snap", status_code=303)


@strada.get("/api/snap")
def api_come_va():
    return snap.come_va(accesso.aperto())


@strada.get("/api/snap/elenco")
def api_elenco():
    with accesso.aperto().lettura() as connessione:
        return scelta.elenco(connessione)


@strada.post("/api/snap/scelte")
def api_scelte(scelte: Annotated[dict, Body()]):
    if snap.lavoro.sta_lavorando:
        raise ErroreOfficina(snap.STA_LAVORANDO)
    try:
        snap.controlla_che_si_uniscano(accesso.aperto(), scelte.get("coppie") or [])
        with accesso.aperto().scrittura() as connessione:
            scelta.scegli(connessione, scelte.get("snap") or [], scelte.get("coppie") or [])
    except (KeyError, TypeError, ValueError, AttributeError) as guasto:
        raise ErroreOfficina(scelta.NON_VALIDA) from guasto
    return {"fatto": True}


@strada.post("/api/snap/{quale}/pezzi")
def api_pezzi(quale: int):
    return {"pezzi": snap.a_pezzi(accesso.aperto(), quale)}


@strada.post("/api/snap/arrivo", dependencies=qui_o_portatile)
def api_arrivo(percorso: str = Form(...)):
    archivio = accesso.aperto()
    base.niente_rete_scritta_a_mano(percorso)
    snap.cambia_arrivo(archivio, Path(base.cartella_per_intero(percorso)))
    return snap.come_va(archivio)


def _fai_partire(arrivo: Path, solo: set[Path]) -> None:
    from officina.importazione import gruppi, scansione

    with accesso.aperto().scrittura() as connessione:
        gruppo = gruppi.trova_o_crea(connessione, snap.GRUPPO)
        scansione.aggiungi_cartella(connessione, arrivo, gruppo, cambia_gruppo=True)
    intera = arrivo.resolve()
    importazione.motore_attuale().prepara([intera], {intera / p.name for p in solo})
    importazione._parti_adesso()


def _sta_importando() -> bool:
    return comune.lavoro is not None and comune.lavoro.sta_lavorando


@strada.post("/api/snap/importa", dependencies=qui_o_portatile)
def api_importa():
    archivio = accesso.aperto()
    snap.importa(archivio, _sta_importando, _fai_partire)
    return snap.come_va(archivio)


@strada.post("/api/snap/ferma")
def api_ferma():
    snap.basta.set()
    return snap.come_va(accesso.aperto())


@strada.get("/snap/{quale}/anteprima")
async def anteprima(quale: int):
    dati = await consegna.subito(snap.anteprima, accesso.aperto(), quale)
    if dati is None:
        return Response(NON_SI_VEDE, status_code=404)
    tipo = "image/webp" if dati[8:12] == b"WEBP" else \
        "image/jpeg" if dati[:2] == b"\xff\xd8" else "image/avif"
    return Response(dati, media_type=tipo, headers=PRIVATO)


@strada.get("/snap/{quale}/strato/{numero}")
async def strato(quale: int, numero: int):
    dati, tipo = await consegna.subito(snap.lo_strato, accesso.aperto(), quale, numero)
    return Response(dati, media_type=tipo, headers=PRIVATO)


def _un_pezzo(richiesta: Request, dati: bytes, tipo: str) -> Response:
    voluto = richiesta.headers.get("range", "")
    testa = {**PRIVATO, "Accept-Ranges": "bytes"}
    if not voluto.startswith("bytes=") or "," in voluto:
        return Response(dati, media_type=tipo, headers=testa)
    da, _, a = voluto[6:].partition("-")
    try:
        inizio = int(da) if da else max(0, len(dati) - int(a))
        fine = min(int(a), len(dati) - 1) if da and a else len(dati) - 1
    except ValueError:
        inizio, fine = 0, -1
    if not 0 <= inizio <= fine:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{len(dati)}"})
    return Response(dati[inizio:fine + 1], status_code=206, media_type=tipo,
                    headers={**testa, "Content-Range": f"bytes {inizio}-{fine}/{len(dati)}"})


@strada.get("/snap/{quale}/guarda")
async def guarda(richiesta: Request, quale: int):
    dati, tipo = await consegna.subito(snap.da_guardare, accesso.aperto(), quale)
    return _un_pezzo(richiesta, dati, tipo)
