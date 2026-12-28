from __future__ import annotations

from itertools import pairwise

from officina.ritocco import maschere
from officina.web import la_tua_mano

VERSIONE = "1"
ACCANTO = 2
TUA, DI_SAM = "tua", "sam"
QUADRUPLE_TAGLIO = "quadruple_taglio"


def _sul_centro(piena, su):
    import cv2
    import numpy

    centri = []
    for quale in (piena, su):
        righe, colonne = numpy.nonzero(quale)
        centri.append((float(numpy.median(colonne)), float(numpy.median(righe))))
    sposta = numpy.float32([[1, 0, round(centri[1][0] - centri[0][0])],
                            [0, 1, round(centri[1][1] - centri[0][1])]])
    alta, larga = piena.shape
    return cv2.warpAffine(piena.astype(numpy.uint8), sposta, (larga, alta),
                          flags=cv2.INTER_NEAREST) > 0


def _differenza(giusta: bytes, altra: bytes) -> tuple[float, float, float] | None:
    prima, dopo = maschere.apri(giusta), maschere.apri(altra)
    if prima is None or dopo is None:
        return None
    dopo = maschere.per_misura(dopo, prima.larghezza, prima.altezza)
    vera, vista = maschere.intera(prima), maschere.intera(dopo)
    if not vera.any() or not vista.any():
        return None
    vista = _sul_centro(vista, vera)
    area, comune = int(vera.sum()), int((vera & vista).sum())
    troppo, manca = int(vista.sum()) - comune, area - comune
    return comune / (area + troppo), troppo / area, manca / area


def fra_vicine(risposte: dict[int, bytes], tue: set[int],
               controlla=lambda: None) -> dict[str, dict]:
    somme: dict[str, list[float]] = {}
    for una, altra in pairwise(sorted(f for f, dati in risposte.items() if dati)):
        if altra - una > ACCANTO:
            continue
        controlla()
        misura = _differenza(risposte[una], risposte[altra])
        if misura is None:
            continue
        chi = f"{TUA if una in tue else DI_SAM} e poi {TUA if altra in tue else DI_SAM}"
        conto = somme.setdefault(chi, [0, 0.0, 0.0, 0.0])
        conto[0] += 1
        for n, valore in enumerate(misura, 1):
            conto[n] += valore
    return {chi: {"coppie": conto[0], "iou": round(conto[1] / conto[0], 4),
                  "troppo": round(conto[2] / conto[0], 4),
                  "manca": round(conto[3] / conto[0], 4)}
            for chi, conto in sorted(somme.items())}


def righe(limite: dict | None, quadruple: dict | None, numeri) -> list[str]:
    fuori = [f"    risposte vicine a confronto, {chi}: coppie {c['coppie']} · iou {c['iou']} · "
             f"troppo {c['troppo']} · manca {c['manca']}" for chi, c in (limite or {}).items()]
    if quadruple:
        fuori.append(f"    quadruple con il taglio: sagome {quadruple['tenute']} · resti "
                     f"{quadruple['resti']}")
        for nome, conti in quadruple["modi"].items():
            fuori.extend(f"      {nome}, {quali}: {numeri(conto)}"
                         for quali, conto in conti.items())
        fuori.extend(la_tua_mano.righe(quadruple.get("mano"), numeri))
    return fuori


__all__ = ["QUADRUPLE_TAGLIO", "VERSIONE", "fra_vicine", "righe"]
