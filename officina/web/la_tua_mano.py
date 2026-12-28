from __future__ import annotations

from officina.ritocco import maschere

VERSIONE = "1"
SPINTE = (-0.05, -0.04, -0.03, -0.02, -0.01, 0.0, 0.01, 0.02, 0.03)
FERMA = 0.0
UNA_SOLA, CHI_E_VICINO, CHI_L_HA_FATTA = ("una misura per tutte", "la mano della sagoma vicina",
                                         "la mano di chi l'ha fatta")
MODI = (UNA_SOLA, CHI_E_VICINO, CHI_L_HA_FATTA)
TUA, DI_SAM, TUTTE = "tua", "sam", "tutte"
POCHE = 20


def spinte(dati: bytes | None) -> dict[float, bytes | None]:
    aperta = maschere.apri(dati) if dati else None
    if aperta is None or not aperta.maschera.any():
        return dict.fromkeys(SPINTE, dati)
    import cv2
    import numpy

    lato = int(aperta.maschera.sum()) ** 0.5
    margine = int(max(SPINTE) * lato) + 2
    piena = maschere.intera(aperta)
    alta, larga = aperta.maschera.shape
    x1, y1 = max(0, aperta.x - margine), max(0, aperta.y - margine)
    pezzo = piena[y1:aperta.y + alta + margine, x1:aperta.x + larga + margine]
    dentro = cv2.distanceTransform(pezzo.astype(numpy.uint8), cv2.DIST_L2, 5)
    fuori = cv2.distanceTransform((~pezzo).astype(numpy.uint8), cv2.DIST_L2, 5)
    tutte: dict[float, bytes | None] = {}
    for spinta in SPINTE:
        quanto = abs(spinta) * lato
        mossa = pezzo if spinta == FERMA else (
            dentro > quanto if spinta < 0 else pezzo | (fuori <= quanto))
        tutte[spinta] = (dati if spinta == FERMA or not mossa.any() else maschere.comprimi(
            mossa, (x1, y1), aperta.larghezza, aperta.altezza))
    return tutte


def migliore(voti: dict[int, dict[float, float]], quali: list[int]) -> float:
    if len(quali) < POCHE:
        return FERMA
    return max(SPINTE, key=lambda s: (sum(voti[f][s] for f in quali), -abs(s)))


def impara(voti: dict[int, dict[float, float]], tue: set[int], vicina,
           note: list[int]) -> tuple[dict[str, dict[int, float]], list[list]]:
    posto = {t: n for n, t in enumerate(sorted(note))}
    meta = {f: posto[vicina(f)] % 2 for f in voti}
    chi = {f: TUA if f in tue else DI_SAM for f in voti}
    misure = {}
    for quale in (0, 1):
        altra = [f for f in sorted(voti) if meta[f] != quale]
        misure[quale, TUTTE] = migliore(voti, altra)
        for mano in (TUA, DI_SAM):
            misure[quale, mano] = migliore(voti, [f for f in altra if chi[f] == mano])
    scelte = {
        UNA_SOLA: {f: misure[meta[f], TUTTE] for f in voti},
        CHI_E_VICINO: {f: misure[meta[f], TUA if vicina(f) in tue else DI_SAM] for f in voti},
        CHI_L_HA_FATTA: {f: misure[meta[f], chi[f]] for f in voti}}
    return scelte, [[quale, mano, spinta] for (quale, mano), spinta in misure.items()]


def misura(risposte: dict[int, bytes], trovate: dict[int, bytes], tue: set[int], vicina,
           note: list[int], esito, controlla=lambda: None) -> dict:
    esiti: dict[int, dict[float, dict]] = {}
    for f, trovata in trovate.items():
        controlla()
        esiti[f] = {s: esito(risposte[f], dati) for s, dati in spinte(trovata).items()}
    voti = {f: {s: float(e["iou"] or 0.0) for s, e in suoi.items()}
            for f, suoi in esiti.items() if risposte[f]}
    scelte, misure = impara(voti, tue, vicina, note)
    return {"misure": misure,
            "esiti": {modo: {f: esiti[f][quali.get(f, FERMA)] for f in esiti}
                      for modo, quali in scelte.items()}}


def righe(dati: dict | None, numeri) -> list[str]:
    if not dati:
        return []
    fuori = ["      quanto stringere (parte di lato, meno è più stretta), imparato sull'altra "
             "metà: " + " · ".join(f"metà {quale + 1} {mano} {spinta:+g}"
                                   for quale, mano, spinta in dati["misure"])]
    for modo, conti in dati["modi"].items():
        fuori.extend(f"      {modo}, {quali}: {numeri(conto)}" for quali, conto in conti.items())
    return fuori


__all__ = ["CHI_E_VICINO", "CHI_L_HA_FATTA", "FERMA", "MODI", "SPINTE", "UNA_SOLA", "VERSIONE",
           "impara", "migliore", "misura", "righe", "spinte"]
