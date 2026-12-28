from __future__ import annotations

import json
import sqlite3

from PIL import Image

from officina.archivio.database import adesso, uno
from officina.descrittori import vettori
from officina.miglioria.profonda import PASSO, PIENO

VOCI = ("luce", "ombre", "contrasto", "colore", "calore")
MASSIMO = 100
RIGHE = 512
GRIGI = (0.213, 0.715, 0.072)


def leggi(dati) -> dict[str, int]:
    if not isinstance(dati, dict) or set(dati) - set(VOCI):
        raise ValueError
    valori = {}
    for voce in VOCI:
        valore = dati.get(voce, 0)
        if isinstance(valore, bool) or not isinstance(valore, int) or abs(valore) > MASSIMO:
            raise ValueError
        valori[voce] = valore
    return valori


def accesa(valori: dict | None) -> bool:
    return bool(valori) and any(valori.values())


def di_file(connessione: sqlite3.Connection, file_id: int | None) -> dict[str, int] | None:
    riga = None if file_id is None else uno(
        connessione, "SELECT valori FROM luci WHERE file_id = ?", file_id)
    if riga is None:
        return None
    valori = leggi(json.loads(riga["valori"]))
    return valori if accesa(valori) else None


def fatta_il(connessione: sqlite3.Connection, file_id: int) -> str | None:
    riga = uno(connessione, "SELECT messa_il FROM luci WHERE file_id = ?", file_id)
    return riga["messa_il"] if riga is not None else None


def scrivi(connessione: sqlite3.Connection, file_id: int, valori: dict | None) -> None:
    connessione.execute(
        "INSERT INTO luci (file_id, valori, messa_il) VALUES (?, ?, ?) "
        "ON CONFLICT(file_id) DO UPDATE SET valori = excluded.valori, "
        "messa_il = excluded.messa_il",
        (file_id, json.dumps(valori or {}), adesso()))


def curve(valori: dict, quanti: int):
    numpy = vettori.numpy_o_spiega()
    x = numpy.arange(quanti, dtype=numpy.float64) / (quanti - 1)
    ombre = valori["ombre"]
    potenza = 1 / (1 + ombre / 110 + (-ombre / 400 if ombre < 0 else 0))
    guadagno = 1 + valori["luce"] / 200
    calore = valori["calore"] / 500
    contrasto = 1 + valori["contrasto"] / 140
    curva = x ** potenza
    fuori = []
    for quanto in (1 + calore, 1.0, 1 - calore):
        chiara = numpy.clip(curva * guadagno * quanto, 0, 1)
        fuori.append(numpy.clip(chiara * contrasto + (1 - contrasto) / 2, 0, 1)
                     .astype(numpy.float32))
    return fuori


def sui_pixel(pixel, valori: dict):
    numpy = vettori.numpy_o_spiega()
    pieno = 255 if pixel.dtype == numpy.uint8 else PIENO
    tre = curve(valori, pieno + 1)
    satura = 1 + valori["colore"] / 100
    fuori = numpy.empty_like(pixel)
    for da in range(0, pixel.shape[0], RIGHE):
        striscia = pixel[da:da + RIGHE]
        colori = numpy.stack([tre[c][striscia[..., c]] for c in range(3)], axis=-1)
        if satura != 1:
            grigio = colori @ numpy.asarray(GRIGI, numpy.float32)
            colori = grigio[..., None] + (colori - grigio[..., None]) * numpy.float32(satura)
        fuori[da:da + RIGHE] = numpy.floor(
            numpy.clip(colori, 0, 1).astype(numpy.float64) * pieno + 0.5).astype(pixel.dtype)
    return fuori


def sulla_foto(immagine: Image.Image, valori: dict) -> Image.Image:
    numpy = vettori.numpy_o_spiega()
    return Image.fromarray(sui_pixel(numpy.asarray(immagine.convert("RGB")), valori), "RGB")


def profonda_con_i_ritocchi(profonda, prima: Image.Image, dopo: Image.Image):
    if dopo is prima:
        return profonda
    numpy = vettori.numpy_o_spiega()
    otto = numpy.asarray(dopo.convert("RGB"))
    cambiati = (numpy.asarray(prima.convert("RGB")) != otto).any(axis=-1)
    pixel = profonda.copy()
    pixel[cambiati] = otto[cambiati].astype(numpy.uint16) * PASSO
    return pixel
