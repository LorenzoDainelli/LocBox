from __future__ import annotations

import hashlib
import io
from collections.abc import Callable

VERSIONE = "2"
IDENTICO, STESSE, PARI, NUOVO, VECCHIO, TAGLIATO, SCRITTA, NON_SO = (
    "identico", "stesse immagini", "pari", "meglio il nuovo", "meglio il vecchio",
    "inquadratura diversa", "scritta diversa", "non si confronta")
ESITI = (IDENTICO, STESSE, PARI, NUOVO, VECCHIO, TAGLIATO, SCRITTA, NON_SO)
STESSA_FORMA = 0.012
QUASI_NIENTE = 0.6
DERIVA = 0.5
PIU_RICCO = 1.10
PIU_RICCA_UNA_FOTO = 1.25
STESSI_PACCHETTI = 0.9
PUNTI = (0.15, 0.4, 0.65, 0.9)
DI_FILA = 3
INTORNO = 0.35
TROPPO_LONTANI = 12.0
ATTORNO_ALLA_SCRITTA = 15
ABBASTANZA_LIBERA = 0.1
LATO_A_ZONE = 120
ZONA = 5
ZONA_DIVERSA = 14.0


def _luce(immagine):
    import numpy

    return numpy.asarray(immagine.convert("L"), dtype=numpy.float32)


def _libera(strato: bytes | None, misura: tuple[int, int]):
    import cv2
    import numpy
    from PIL import Image

    if strato is None:
        return numpy.ones((misura[1], misura[0]), dtype=bool)
    with Image.open(io.BytesIO(strato)) as letto:
        alfa = numpy.asarray(letto.convert("RGBA").getchannel("A").resize(misura))
    largo = max(3, ATTORNO_ALLA_SCRITTA * misura[0] // 720) | 1
    return cv2.dilate((alfa > 0).astype(numpy.uint8), numpy.ones((largo, largo), numpy.uint8)) == 0


def _pari_luce(una, altra, dove):
    import numpy

    a, b = una[dove], altra[dove]
    fuori = altra + (a.mean() - b.mean())
    return fuori, float(numpy.abs(una - fuori)[dove].mean())


def _dettagli(luce, dove) -> float:
    import cv2
    import numpy

    fine = luce - cv2.GaussianBlur(luce, (0, 0), 1.0)
    return float(numpy.square(fine[dove]).mean()) ** 0.5


def _quanto_piu_ricca(vecchia, nuova, strato: bytes | None) -> tuple[float, float] | None:
    from PIL import Image

    fuori = []
    for misura in {vecchia.size, nuova.size}:
        dove = _libera(strato, misura)
        if dove.mean() < ABBASTANZA_LIBERA:
            return None
        luce, sua = (_luce(i if i.size == misura else i.resize(misura, Image.Resampling.LANCZOS))
                     for i in (vecchia, nuova))
        sua, distanza = _pari_luce(luce, sua, dove)
        fuori.append((_dettagli(sua, dove) / max(_dettagli(luce, dove), 1e-3), distanza))
    return max(fuori, key=lambda v: max(v[0], 1 / max(v[0], 1e-3)))


def _zona_piu_diversa(una, altra, strato: bytes | None) -> float:
    import cv2
    import numpy
    from PIL import Image

    misura = LATO_A_ZONE, max(ZONA, round(LATO_A_ZONE * una.height / una.width))
    a, b = (_luce(i.resize(misura, Image.Resampling.BOX)) for i in (una, altra))
    dove = _libera(strato, misura)
    if not dove.any():
        return 0.0
    b = b + numpy.median((a - b)[dove])
    vicini = numpy.ones((3, 3), numpy.uint8)
    sopra = numpy.maximum(a - cv2.dilate(b, vicini), b - cv2.dilate(a, vicini))
    sotto = numpy.maximum(cv2.erode(b, vicini) - a, cv2.erode(a, vicini) - b)
    scarto = numpy.maximum(0, numpy.maximum(sopra, sotto)) * dove
    return float(cv2.blur(scarto, (ZONA, ZONA)).max())


def _stessa_forma(una, altra) -> bool:
    return abs(una.width / una.height / (altra.width / altra.height) - 1) <= STESSA_FORMA


def _ripassata(immagine, tavole: dict, campioni: int):
    from PIL import Image

    fuori = io.BytesIO()
    immagine.save(fuori, "JPEG", qtables=tavole, subsampling=campioni)
    with Image.open(fuori) as letta:
        return _luce(letta)


def _viene_da(figlia, tavole, campioni, madre, dove, distanza: float) -> float:
    if not tavole or campioni not in (0, 1, 2):
        return 1.0
    _, resta = _pari_luce(_luce(figlia), _ripassata(madre, tavole, campioni), dove)
    return resta / distanza


def _giudica(ricchezza: float, soglia: float) -> str:
    return NUOVO if ricchezza >= soglia else VECCHIO if ricchezza <= 1 / soglia else PARI


def foto(vecchia: bytes, nuova: bytes, strato: bytes | None = None) -> dict:
    from PIL import Image, ImageOps, JpegImagePlugin

    if vecchia == nuova:
        return {"esito": IDENTICO}
    lette, tavole, campioni = [], [], []
    for dati in (vecchia, nuova):
        with Image.open(io.BytesIO(dati)) as letta:
            jpeg = letta.format == "JPEG"
            tavole.append(dict(letta.quantization) if jpeg else {})
            campioni.append(JpegImagePlugin.get_sampling(letta) if jpeg else -1)
            lette.append(ImageOps.exif_transpose(letta).convert("RGB"))
    una, altra = lette
    misure = {"vecchio": list(una.size), "nuovo": list(altra.size)}
    if not _stessa_forma(una, altra):
        return {"esito": TAGLIATO, **misure}
    if una.size == altra.size and strato is None and una.tobytes() == altra.tobytes():
        return {"esito": STESSE, **misure}
    stessa_misura = una.size == altra.size
    visto = _quanto_piu_ricca(una, altra, strato)
    if visto is None or visto[1] > TROPPO_LONTANI:
        return {"esito": NON_SO, **misure}
    ricchezza, distanza = visto
    fuori = {**misure, "distanza": round(distanza, 2), "ricchezza": round(ricchezza, 3)}
    zona = _zona_piu_diversa(una, altra, strato)
    fuori["zona"] = round(zona, 1)
    if zona > ZONA_DIVERSA:
        return {"esito": SCRITTA, **fuori}
    if distanza < QUASI_NIENTE and stessa_misura:
        return {"esito": PARI, **fuori}
    if stessa_misura:
        dove = _libera(strato, una.size)
        dal_nuovo = _viene_da(una, tavole[0], campioni[0], altra, dove, distanza)
        dal_vecchio = _viene_da(altra, tavole[1], campioni[1], una, dove, distanza)
        fuori |= {"dal_nuovo": round(dal_nuovo, 3), "dal_vecchio": round(dal_vecchio, 3)}
        if min(dal_nuovo, dal_vecchio) < DERIVA:
            return {"esito": NUOVO if dal_nuovo < dal_vecchio else VECCHIO, **fuori}
    return {"esito": _giudica(ricchezza, PIU_RICCA_UNA_FOTO), **fuori}


def _pacchetti(sorgente) -> tuple[list[bytes], float]:
    from officina.immagini import fotogrammi
    from officina.sicuro.dall_archivio import apri_av, per_av

    segni = []
    with per_av(sorgente) as letto, apri_av(fotogrammi.decodificatore(), letto) as dentro:
        traccia = dentro.streams.video[0]
        durata = float(traccia.duration * traccia.time_base) if traccia.duration \
            else float(dentro.duration or 0) / 1_000_000
        segni = [hashlib.blake2b(bytes(p), digest_size=8).digest()
                 for p in dentro.demux(traccia) if p.size]
    return segni, durata


def _quadri(sorgente, da: float, a: float) -> list:
    from officina.immagini import fotogrammi
    from officina.sicuro.dall_archivio import apri_av, per_av

    fuori = []
    with per_av(sorgente) as letto, apri_av(fotogrammi.decodificatore(), letto) as dentro:
        traccia = dentro.streams.video[0]
        inizio = traccia.start_time or 0
        dentro.seek(max(inizio, inizio + int(da / float(traccia.time_base))), stream=traccia,
                    backward=True)
        for quadro in dentro.decode(traccia):
            quando = float((quadro.pts - inizio) * traccia.time_base)
            if quando > a:
                break
            if quando >= da:
                fuori.append(fotogrammi._quadro_a_immagine(quadro, None).convert("RGB"))
    return fuori


def _il_gemello(quadro, altri: list):
    import numpy

    piccolo = _luce(quadro.resize((96, 96)))
    lontani = [float(numpy.abs(piccolo - _luce(a.resize((96, 96)))).mean()) for a in altri]
    return altri[lontani.index(min(lontani))]


def video(vecchio, pezzi: list, strati: dict[int, bytes],
          basta: Callable[[], bool] = lambda: False) -> dict:
    import numpy

    suoi, durata = _pacchetti(vecchio)
    nuovi = [_pacchetti(p) for p in pezzi]
    tutti = [s for segni, _ in nuovi for s in segni]
    quanti = len(set(suoi) & set(tutti)) / max(1, len(set(tutti)))
    misure = {"pezzi": len(pezzi), "uguali": round(quanti, 3), "durata_vecchio": round(durata, 2),
              "durata_nuovo": round(sum(d for _, d in nuovi), 2)}
    if quanti >= STESSI_PACCHETTI:
        return {"esito": STESSE, **misure}
    ricchezze, distanze, zone, passato = [], [], [], 0.0
    for n, (pezzo, (_, lungo)) in enumerate(zip(pezzi, nuovi, strict=True)):
        for punto in PUNTI[n % 2::2] if len(pezzi) > 1 else PUNTI:
            if basta():
                return {}
            da = lungo * punto
            miei = _quadri(pezzo, da, da + 0.2)[:DI_FILA]
            loro = _quadri(vecchio, max(0.0, passato + da - INTORNO), passato + da + 0.2 + INTORNO)
            if not miei or not loro:
                continue
            if not _stessa_forma(miei[0], loro[0]):
                return {"esito": TAGLIATO, **misure, "vecchio": list(loro[0].size),
                        "nuovo": list(miei[0].size)}
            misure |= {"vecchio": list(loro[0].size), "nuovo": list(miei[0].size)}
            for quadro in miei:
                gemello = _il_gemello(quadro, loro)
                visto = _quanto_piu_ricca(gemello, quadro, strati.get(n))
                if visto is not None:
                    ricchezze.append(visto[0])
                    distanze.append(visto[1])
                    zone.append(_zona_piu_diversa(gemello, quadro, strati.get(n)))
        passato += lungo
    if not ricchezze or float(numpy.median(distanze)) > TROPPO_LONTANI:
        return {"esito": NON_SO, **misure}
    ricchezza = float(numpy.median(ricchezze))
    zona = float(numpy.median(zone))
    esito = SCRITTA if zona > ZONA_DIVERSA else _giudica(ricchezza, PIU_RICCO)
    return {"esito": esito, **misure, "ricchezza": round(ricchezza, 3), "zona": round(zona, 1),
            "distanza": round(float(numpy.median(distanze)), 2)}


__all__ = ["ESITI", "VERSIONE", "foto", "video"]
