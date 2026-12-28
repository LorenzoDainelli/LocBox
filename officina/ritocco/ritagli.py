from __future__ import annotations

import json
import math
import os
import sqlite3
from pathlib import Path

from PIL import Image

from officina import registro
from officina.archivio.database import adesso, uno
from officina.descrittori import vettori
from officina.errori import ErroreOfficina
from officina.importazione import impronta, miniature
from officina.miglioria import attesa, date, metadati
from officina.miglioria.profonda import Profonda, a_sedici
from officina.modello import file_media, tolti
from officina.modello import scatti as scatti_
from officina.ritocco import anteprime, copia, elenco, in_chiaro, tagli
from officina.ritocco import taglio as taglio_
from officina.sicuro.ricevuti import con_il_file

GIRO_MASSIMO = 15
MINIMO = 0.02
QUASI_INTERO = 0.999
TOLLERANZA = 1e-3
CAMPI = ("x", "y", "w", "h", "a")
SENZA_FORMATO = "Questo formato non si può ritagliare: lo scatto non è stato toccato."
LIVE = "Per ora le foto live non si ritagliano: il loro video resterebbe com'è."
NON_SCRITTO = ("Non sono riuscito a scrivere la foto ritagliata nella cartella "
               "dell'originale. La foto resta com'è.")
CHIUSO = ("Questa foto c'è solo nell'Archivio sicuro, che è chiuso: aprilo e riprova. "
          "Niente è stato toccato.")
NON_ENTRATA = "L'Archivio sicuro non ha preso la foto ritagliata. La foto resta com'è."
GIA_FATTO = "Questo ritaglio c'è già, uguale: non ne faccio un altro."
GIA_VIA = "Questo ritaglio non c'è più."
RESTA_CIFRATA = ("Il ritaglio resta cifrato nell'Archivio sicuro, perché da lì non cancello "
                 "niente. Nel programma non c'è più.")
RESTA_IN_CARTELLA = ("Il ritaglio è rimasto nella cartella: non sono riuscito a metterlo nel "
                     "cestino. Nel programma non c'è più.")


class RitaglioFermato(ErroreOfficina):
    codice = "ritaglio_fermato"


def leggi(dati) -> dict[str, float]:
    if not isinstance(dati, dict) or set(dati) - set(CAMPI):
        raise ValueError
    letto = {}
    for campo in CAMPI:
        valore = dati.get(campo)
        if isinstance(valore, bool) or not isinstance(valore, (int, float)) \
                or not math.isfinite(valore):
            raise ValueError
        letto[campo] = float(valore)
    if abs(letto["a"]) > GIRO_MASSIMO or not all(
            MINIMO <= letto[lato] <= 1 + TOLLERANZA for lato in ("w", "h")):
        raise ValueError
    if not all(-TOLLERANZA <= letto[da] <= 1 for da in ("x", "y")):
        raise ValueError
    return letto


def cambia(taglio: dict | None) -> bool:
    return taglio is not None and bool(
        taglio["a"] or taglio["w"] < QUASI_INTERO or taglio["h"] < QUASI_INTERO)


def dentro(taglio: dict, forma: float, scarto: float = 1e-6) -> bool:
    angolo = math.radians(taglio["a"])
    coseno, seno = math.cos(angolo), math.sin(angolo)
    cx = (taglio["x"] + taglio["w"] / 2) * forma
    cy = taglio["y"] + taglio["h"] / 2
    for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x, y = i * taglio["w"] / 2 * forma, j * taglio["h"] / 2
        a, b = cx + x * coseno + y * seno, cy - x * seno + y * coseno
        if not (-scarto < a < forma + scarto and -scarto < b < 1 + scarto):
            return False
    return True


def stringi(taglio: dict, forma: float) -> dict:
    if dentro(taglio, forma):
        return taglio

    def largo(quanto: float) -> dict:
        resto = (1 - quanto) / 2
        return {**taglio, "w": taglio["w"] * quanto, "h": taglio["h"] * quanto,
                "x": taglio["x"] + taglio["w"] * resto, "y": taglio["y"] + taglio["h"] * resto}

    basso, alto = 0.0, 1.0
    for _ in range(24):
        mezzo = (basso + alto) / 2
        if dentro(largo(mezzo), forma):
            basso = mezzo
        else:
            alto = mezzo
    return largo(basso)


def riquadro_intero(taglio: dict, larga: int, alta: int) -> tuple[int, int, int, int]:
    x1 = min(larga - 1, max(0, round(taglio["x"] * larga)))
    y1 = min(alta - 1, max(0, round(taglio["y"] * alta)))
    x2 = min(larga, max(x1 + 1, round((taglio["x"] + taglio["w"]) * larga)))
    y2 = min(alta, max(y1 + 1, round((taglio["y"] + taglio["h"]) * alta)))
    return x1, y1, x2, y2


def _gira(immagine: Image.Image, taglio: dict) -> Image.Image:
    larga, alta = immagine.size
    fuori = (max(1, math.floor(taglio["w"] * larga)), max(1, math.floor(taglio["h"] * alta)))
    angolo = math.radians(taglio["a"])
    coseno, seno = math.cos(angolo), math.sin(angolo)
    cx, cy = (taglio["x"] + taglio["w"] / 2) * larga, (taglio["y"] + taglio["h"] / 2) * alta
    mezza, meta = fuori[0] / 2, fuori[1] / 2
    conti = (coseno, seno, cx - mezza * coseno - meta * seno,
             -seno, coseno, cy + mezza * seno - meta * coseno)
    return immagine.transform(fuori, Image.Transform.AFFINE, conti, Image.Resampling.BICUBIC)


def ritaglia(immagine: Image.Image, taglio: dict) -> Image.Image:
    larga, alta = immagine.size
    taglio = stringi(taglio, larga / alta)
    if taglio["a"]:
        return _gira(immagine, taglio)
    return immagine.crop(riquadro_intero(taglio, larga, alta))


def ritaglia_profonda(pixel, taglio: dict):
    alta, larga = pixel.shape[:2]
    taglio = stringi(taglio, larga / alta)
    if not taglio["a"]:
        x1, y1, x2, y2 = riquadro_intero(taglio, larga, alta)
        return pixel[y1:y2, x1:x2].copy()
    numpy = vettori.numpy_o_spiega()
    return numpy.stack([a_sedici(numpy.asarray(_gira(
        Image.fromarray(pixel[..., c].astype(numpy.float32), "F"), taglio)))
        for c in range(pixel.shape[2])], axis=-1)


def _scrivi(da: copia.Partenza, ritocchi, luce: dict | None, taglio: dict, verso: Path,
            formato: str, quando: dict | None) -> None:
    foto, disegnata, profonda = copia.disegna_tutto(da.sorgente, ritocchi, luce, True)
    tagliata = ritaglia(disegnata, taglio)
    tagliata.info.clear()
    if profonda is not None:
        profonda = Profonda(ritaglia_profonda(profonda.pixel, taglio), profonda.bit,
                            profonda.colore, profonda.scatole)
    alfa = ritaglia(foto.alfa, taglio) if foto.alfa is not None else None
    metadati.salva(tagliata, anteprime.via(foto.metadati), verso, formato, alfa, profonda)
    if quando is None:
        date.copia(da.sorgente, verso)
    else:
        date.rimetti(verso, quando)


def _fonte(archivio, scatto_id: int, file_id: int, da: copia.Partenza) -> tagli.Sorgente:
    with archivio.lettura() as connessione:
        ritoccata = copia.ritoccata(connessione, file_id)
    mostrata = ritoccata["impronta_copia"] if ritoccata is not None else da.impronta_base
    return tagli.Sorgente(scatto_id, file_id, da.sorgente, mostrata,
                          casa=da.copia if da.trovata is not None else None, posto=da.copia)


def _per_la_foto(errore: taglio_.TaglioFermato) -> RitaglioFermato:
    if str(errore) == tagli.ARCHIVIO_CHIUSO:
        return RitaglioFermato(CHIUSO, codice=copia.SICURO_CHIUSO)
    if str(errore) == tagli.NON_SCRITTO:
        return RitaglioFermato(NON_SCRITTO)
    return RitaglioFermato(NON_ENTRATA)


@con_il_file
def fai(archivio, file_id: int, taglio: dict, nuovi: list[dict],
        luce: dict | None = None) -> dict:
    with copia._UNO_ALLA_VOLTA:
        return _fai(archivio, file_id, taglio, nuovi, luce)


def _fai(archivio, file_id: int, taglio: dict, nuovi: list[dict], luce: dict | None) -> dict:
    if copia.e_una_live(archivio, file_id):
        raise RitaglioFermato(LIVE)
    da = copia.partenza(archivio, file_id, True)
    try:
        formato = metadati.formato_di(da.copia)
    except ValueError as errore:
        raise RitaglioFermato(SENZA_FORMATO) from errore
    da.ancora_lei()
    quando = da.le_date()
    with archivio.lettura() as connessione:
        media = file_media.per_id(connessione, file_id)
        ritocchi = [*elenco.di_file(connessione, file_id),
                    *(copia.come_ritocco(nuovo) for nuovo in nuovi)]
    if media is None or media["genere"] != "immagine":
        raise RitaglioFermato(GIA_VIA)
    fonte = _fonte(archivio, media["scatto_id"], file_id, da)
    lavoro = None if da.trovata is None else attesa.prepara(da.in_attesa(archivio))
    uscita = tagli.Uscita("pezzo", [])
    uscita.provvisorio = tagli._provvisorio(da.copia, 0, lavoro)
    try:
        _scrivi(da, ritocchi, luce, taglio, uscita.provvisorio, formato, quando)
        uscita.impronta = impronta.del_file(uscita.provvisorio)
        with archivio.lettura() as connessione:
            if file_media.per_impronta(connessione, uscita.impronta) is not None:
                raise RitaglioFermato(GIA_FATTO)
        usati = tagli._numera(fonte, [uscita], [])
        tagli._al_suo_posto(archivio, fonte, [uscita], usati)
    except taglio_.TaglioFermato as errore:
        tagli._via_il_chiaro(uscita)
        raise _per_la_foto(errore) from None
    except OSError as errore:
        tagli._via_il_chiaro(uscita)
        registro.avviso("ritaglio.non_scritto", motivo=registro.tipo_di(errore))
        raise RitaglioFermato(NON_SCRITTO) from errore
    except BaseException:
        tagli._via_il_chiaro(uscita)
        raise
    try:
        with archivio.scrittura() as connessione:
            scatto = scatti_.per_id(connessione, media["scatto_id"])
            fatto_il = adesso()
            nuovo_file, nuovo = tagli.nasce_lo_scatto(connessione, fonte, scatto, media, uscita,
                                                      "immagine", fatto_il)
            connessione.execute(
                "INSERT INTO ritagli (scatto_id, da_scatto_id, come, fatto_il) "
                "VALUES (?, ?, ?, ?)",
                (nuovo, media["scatto_id"], json.dumps({**taglio, "luce": luce}), fatto_il))
            if uscita.in_chiaro is not None:
                in_chiaro.segna(connessione, nuovo_file, uscita.in_chiaro, uscita.impronta)
    except BaseException:
        if uscita.in_chiaro is None and uscita.finale is not None:
            _via_se_e_mia(uscita)
        tagli._via_il_chiaro(uscita)
        raise
    if uscita.in_chiaro is not None:
        try:
            in_chiaro.butta(archivio, uscita.in_chiaro)
        except Exception as guasto:                     # noqa: BLE001
            registro.errore("ritaglio.cestino_guasto", **registro.dove_si_e_rotto(guasto))
    _miniatura(archivio, nuovo_file)
    registro.evento("ritaglio.fatto", scatto=nuovo, nell_archivio=uscita.in_chiaro is not None)
    return {"scatto": nuovo, "file": nuovo_file, "da": media["scatto_id"]}


def _via_se_e_mia(uscita) -> None:
    try:
        os.unlink(uscita.finale)
    except OSError as errore:
        registro.avviso("ritaglio.rimasto", motivo=registro.tipo_di(errore))


def _miniatura(archivio, file_id: int) -> None:
    with archivio.lettura() as connessione:
        riga = file_media.per_id(connessione, file_id)
    try:
        miniature.per_file(archivio, riga, int(archivio.impostazione("miniatura_lato") or 640),
                           anche_dall_archivio=True)
    except Exception as errore:                         # noqa: BLE001
        registro.avviso("ritaglio.miniatura_non_fatta", **registro.dove_si_e_rotto(errore))


def da_dove(connessione: sqlite3.Connection, scatto_id: int) -> int | None:
    riga = uno(connessione, "SELECT da_scatto_id FROM ritagli WHERE scatto_id = ?", scatto_id)
    return riga["da_scatto_id"] if riga is not None else None


def annulla(archivio, scatto_id: int) -> dict:
    with archivio.scrittura() as connessione:
        riga = uno(connessione,
                   "SELECT r.da_scatto_id, f.id AS file_id, f.impronta FROM ritagli r "
                   "JOIN file_media f ON f.scatto_id = r.scatto_id WHERE r.scatto_id = ?",
                   scatto_id)
        if riga is None:
            raise RitaglioFermato(GIA_VIA)
        dove = uno(connessione, "SELECT percorso, presente FROM percorsi WHERE file_id = ? "
                   "ORDER BY presente DESC, id LIMIT 1", riga["file_id"])
        percorso = Path(dove["percorso"]) if dove is not None else None
        cifrato = (percorso is not None and not dove["presente"]
                   and not os.path.lexists(percorso))
        tolti.togli(connessione, scatto_id)
    avviso = ""
    if cifrato:
        avviso = RESTA_CIFRATA
    elif percorso is not None and percorso.is_file() and (
            impronta.del_file(percorso) != riga["impronta"] or not tagli._butta(percorso)):
        avviso = RESTA_IN_CARTELLA
    registro.evento("ritaglio.annullato", cifrato=cifrato)
    return {"da": riga["da_scatto_id"], "avviso": avviso}
