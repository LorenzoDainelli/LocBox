from __future__ import annotations

import statistics

from officina.web import due_sensi

VERSIONE = "1"
INGRANDITO, ALTRE = CHI = ("ingrandito", "altre sagome")
PRIMO_GIRO = "ingrandito, primo giro"
TROPPO, MANCA = 0.05, 0.03
VICINE = 50
MINUSCOLA = 0.25


def arrivato(due: dict | None) -> bool:
    for come in (due_sensi.SENZA, due_sensi.CON):
        conto = (((due or {}).get("modi") or {}).get(f"{due_sensi.SCELTA}, {come}")
                 or {}).get("tutti")
        if conto and conto["troppo"] < TROPPO and conto["manca"] <= MANCA:
            return True
    return False


def minuscole(aree: dict[int, tuple[float, float]]) -> set[int]:
    fuori = set()
    for f, (area, _) in aree.items():
        vicine = [a for g, (a, _) in aree.items() if g != f and abs(g - f) <= VICINE]
        if vicine and area < MINUSCOLA * statistics.median(vicine):
            fuori.add(f)
    return fuori


def oltre_il_bordo(tele: tuple | None, entro: float) -> dict:
    import cv2
    import numpy

    if tele is None:
        return {"c_e": True, "iou": 0.0, "trovato": False, "troppo": 0.0, "manca": 1.0}
    vera, vista = (numpy.asarray(m, dtype=bool) for m in tele)
    area = int(vera.sum())

    def lontano_da(piena):
        return cv2.distanceTransform((~piena).astype(numpy.uint8), cv2.DIST_L2, 5) > entro

    troppo = int((vista & ~vera & lontano_da(vera)).sum()) if area else 0
    manca = int((vera & ~vista & lontano_da(vista)).sum()) if vista.any() else area
    iou = (area - manca) / (area + troppo) if area else 0.0
    return {"c_e": True, "iou": round(iou, 4), "trovato": iou >= 0.5,
            "troppo": round(troppo / area, 4) if area else 0.0,
            "manca": round(manca / area, 4) if area else 0.0}


def righe(causa: dict, numeri) -> list[str]:
    fuori = []
    for chi in CHI:
        dati = causa.get(chi)
        if not dati:
            continue
        if dati.get("non_serve"):
            fuori.append(f"    {chi}: l'oggetto prende già quasi tutto il quadro, non serve")
        if dati.get("come"):
            fuori.append(f"    {chi}: " + " · ".join(f"{k} {v}" for k, v in dati["come"].items()))
        for nome, conti in (dati.get("bordo") or {}).items():
            fuori.extend(f"      {nome}, {quali}: {numeri(conto)}"
                         for quali, conto in conti.items())
        if dati.get("sensi"):
            fuori.extend(due_sensi.righe(dati["sensi"], numeri, chi))
    return fuori


__all__ = ["ALTRE", "CHI", "INGRANDITO", "PRIMO_GIRO", "VERSIONE", "arrivato", "minuscole",
           "oltre_il_bordo", "righe"]
