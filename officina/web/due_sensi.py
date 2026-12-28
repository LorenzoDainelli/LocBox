from __future__ import annotations

from itertools import pairwise

from officina.ritocco import maschere, segui
from officina.web import taglio_del_resto

VERSIONE = "2"
DUE_SENSI = "due_sensi"
FASCIA = 0.06
POCO = 0.02
ATTACCATO = 2.0
VICINO, DISTANZA, PROVA, SCELTA = ("solo dalla più vicina", "pesa la distanza",
                                   "pesa la controprova", "sceglie la controprova")
MODI = (VICINO, DISTANZA, PROVA, SCELTA)
SENZA, CON, MISURATO = "senza taglio", "con il taglio", "con il taglio misurato"
INTERA = "intera"
QUOTE = (0.0, 0.25, 0.5, 0.75)
SUO = 0.5


def _ferme(tenute: dict[int, bytes]) -> list[int]:
    return sorted(int(f) for f, dati in tenute.items() if dati)


def coppie(tenute: dict[int, bytes]) -> list[tuple[int, int]]:
    return list(pairwise(_ferme(tenute)))


def controprove(tenute: dict[int, bytes]) -> tuple[list, list]:
    fra = coppie(tenute)
    return ([segui.Tratto(una, altra, altra) for una, altra in fra],
            [segui.Tratto(altra, una, una) for una, altra in fra])


def tratti(tenute: dict[int, bytes], letti: list[int]) -> tuple[list, list]:
    ferme = _ferme(tenute)
    if not ferme:
        return [], []
    ancore = {f: {"manuale": True, "maschera": tenute[f]} for f in ferme}
    avanti, indietro = [], []
    for prima, dopo in pairwise([None, *ferme, None]):
        dentro = [f for f in letti if (prima is None or f > prima) and (dopo is None or f < dopo)]
        if not dentro:
            continue
        if prima is not None:
            avanti.append(segui.Tratto(prima, prima + 1, max(dentro),
                                       segui.scegli_guide(ancore, prima, False)))
        if dopo is not None:
            indietro.append(segui.Tratto(dopo, min(dentro), dopo - 1,
                                         segui.scegli_guide(ancore, dopo, True)))
    return avanti, indietro


def _strada(tratto) -> tuple[int, int]:
    return min(tratto.da, tratto.inizio), max(tratto.da, tratto.fine)


def in_fette(tratti_: list, quanti: int) -> list[tuple[int, int]]:
    fette: list[tuple[int, int]] = []
    for inizio, fine in sorted({_strada(t) for t in tratti_}, key=lambda s: (s[0], -s[1])):
        if fette and (fine <= fette[-1][1] or fine - fette[-1][0] < quanti):
            fette[-1] = fette[-1][0], max(fine, fette[-1][1])
        else:
            fette.append((inizio, fine))
    return fette


def della_fetta(tratti_: list, fetta: tuple[int, int], fette: list[tuple[int, int]]) -> list:
    def sua(tratto) -> tuple[int, int]:
        inizio, fine = _strada(tratto)
        return next(f for f in fette if f[0] <= inizio and fine <= f[1])

    return [t for t in tratti_ if sua(t) == fetta]


def quanto_ci_si_fida(tenute: dict[int, bytes], arrivi_avanti: dict[int, bytes],
                      arrivi_indietro: dict[int, bytes], esito) -> dict[tuple[int, int], tuple]:
    def voto(f: int, arrivata: bytes | None) -> float:
        return float(esito(tenute[f], arrivata)["iou"]) if arrivata else 0.0

    return {(una, altra): (voto(altra, arrivi_avanti.get(altra)),
                           voto(una, arrivi_indietro.get(una)))
            for una, altra in coppie(tenute)}


def pesi(modo: str, f: int, una: int, altra: int, fiducia: tuple) -> tuple[float, float]:
    lungo = altra - una
    strada = (f - una) / lungo, (altra - f) / lungo
    if modo == VICINO:
        return (1.0, 0.0) if strada[0] <= strada[1] else (0.0, 1.0)
    errori = strada if modo == DISTANZA else tuple(
        (POCO + 1.0 - voto) * quanto for voto, quanto in zip(fiducia, strada, strict=True))
    if modo == SCELTA:
        return (1.0, 0.0) if errori[0] <= errori[1] else (0.0, 1.0)
    somma = errori[0] + errori[1]
    return errori[1] / somma, errori[0] / somma


def _dal_bordo(piena, fascia: float):
    import cv2
    import numpy

    dentro = cv2.distanceTransform(piena.astype(numpy.uint8), cv2.DIST_L2, 5)
    fuori = cv2.distanceTransform((~piena).astype(numpy.uint8), cv2.DIST_L2, 5)
    return numpy.clip(dentro - fuori, -fascia, fascia)


def _i_pezzi_grossi(fusa, solo_suo, comune, peso: float, area: int) -> None:
    import cv2
    import numpy

    grosso = taglio_del_resto.solo_il_grosso(solo_suo, area)
    if not grosso.any():
        return
    lontano = cv2.distanceTransform((~comune).astype(numpy.uint8), cv2.DIST_L2, 5)
    quanti, etichette = cv2.connectedComponents(grosso.astype(numpy.uint8), connectivity=8)
    for n in range(1, quanti):
        qui = etichette == n
        distanze = lontano[qui]
        vicino, fondo = float(distanze.min()), float(distanze.max())
        if comune.any() and vicino <= ATTACCATO:
            fusa[qui] = distanze <= vicino + peso * (fondo - vicino)
        else:
            fusa[qui] = peso >= 0.5


def fondi(una: bytes | None, altra: bytes | None, quanto: tuple[float, float]) -> bytes | None:
    if una == altra or quanto[1] <= 0.0:
        return una
    if quanto[0] <= 0.0:
        return altra
    import numpy

    prima, seconda = (maschere.apri(dati) if dati else None for dati in (una, altra))
    misura = prima or seconda
    if misura is None:
        return None
    larga, alta = misura.larghezza, misura.altezza
    piene = [numpy.zeros((alta, larga), dtype=bool) if m is None
             else maschere.intera(maschere.per_misura(m, larga, alta)) for m in (prima, seconda)]
    vince = 0 if quanto[0] >= quanto[1] else 1
    aree = [int(piena.sum()) for piena in piene]
    if not all(aree):
        return (una, altra)[vince] if aree[vince] else None
    fascia = max(2.0, FASCIA * max(aree) ** 0.5)
    voto = sum(peso * _dal_bordo(piena, fascia)
               for peso, piena in zip(quanto, piene, strict=True))
    fusa = voto > 0
    for peso, sua, sola in ((quanto[0], piene[0], piene[1]), (quanto[1], piene[1], piene[0])):
        _i_pezzi_grossi(fusa, sua & ~sola, piene[0] & piene[1], peso, max(aree))
    return maschere.comprimi(fusa, (0, 0), larga, alta) if fusa.any() else None


def unisci(modo: str, avanti: dict[int, bytes], indietro: dict[int, bytes], letti: list[int],
           fiducia: dict[tuple[int, int], tuple], controlla=lambda: None) -> dict[int, bytes]:
    fra = sorted(fiducia)
    fuori = {}
    for f in letti:
        controlla()
        posto = next(((una, altra) for una, altra in fra if una < f < altra), None)
        if posto is None:
            fuori[f] = avanti.get(f) or indietro.get(f)
        else:
            fuori[f] = fondi(avanti.get(f), indietro.get(f),
                             pesi(modo, f, *posto, fiducia[posto]))
    return fuori


def varianti(tagli) -> list[tuple]:
    return [(INTERA, 1.0), *((nome, quota) for nome in tagli for quota in QUOTE),
            (taglio_del_resto.A_META, 0.5)]


def fino_a(corta, lunga, quota: float):
    import cv2
    import numpy

    fuori = corta.copy()
    pezzi = lunga & ~corta
    if not corta.any() or not pezzi.any():
        return fuori
    lontano = cv2.distanceTransform((~corta).astype(numpy.uint8), cv2.DIST_L2, 5)
    quanti, etichette = cv2.connectedComponents(pezzi.astype(numpy.uint8), connectivity=8)
    for n in range(1, quanti):
        qui = etichette == n
        distanze = lontano[qui]
        vicino, fondo = float(distanze.min()), float(distanze.max())
        fuori[qui] = distanze <= vicino + quota * (fondo - vicino)
    return fuori


def variante(quale: tuple, intera: bytes | None, tagliate: dict[str, bytes | None]) -> bytes | None:
    nome, quota = quale
    if nome == INTERA or intera is None:
        return intera
    if nome == taglio_del_resto.A_META:
        return taglio_del_resto.metti_insieme(nome, *tagliate.values())
    corta = tagliate.get(nome)
    if corta is None or corta == intera or not quota:
        return intera if corta is None else corta
    prima, dopo = maschere.apri(corta), maschere.apri(intera)
    if prima is None or dopo is None:
        return intera
    dopo = maschere.per_misura(dopo, prima.larghezza, prima.altezza)
    fuori = fino_a(maschere.intera(prima), maschere.intera(dopo), quota)
    return maschere.comprimi(fuori, (0, 0), prima.larghezza, prima.altezza)


def scegli_le_varianti(voti: dict[tuple, dict[tuple, float]]) -> dict[tuple, tuple]:
    if not voti:
        return {}
    quali = list(next(iter(voti.values())))
    medie = {q: sum(suoi[q] for suoi in voti.values()) / len(voti) for q in quali}
    return {chi: max(quali, key=lambda q, suoi=suoi: SUO * suoi[q] + (1.0 - SUO) * medie[q])
            for chi, suoi in voti.items()}


def di_solito(voti: dict[tuple, dict[tuple, float]]) -> tuple:
    if not voti:
        return INTERA, 1.0
    quali = list(next(iter(voti.values())))
    return max(quali, key=lambda q: sum(suoi[q] for suoi in voti.values()))


def righe(dati: dict | None, numeri, chi: str = "dai due sensi") -> list[str]:
    if not dati:
        return []
    fuori = [f"    {chi}, controprova (arrivo sulla sagoma nota): " + " · ".join(
        f"{una}-{altra} avanti {a} indietro {i}" for una, altra, a, i in dati["fiducia"])]
    misurati = dati.get("misurati") or []
    if misurati:
        fuori.append(f"    {chi}, taglio misurato: " + " · ".join(
            f"{da} verso {arrivo} {nome} {quota} voto {prima} diventa {dopo}"
            for da, arrivo, nome, quota, prima, dopo in misurati))
    for nome, conti in dati["modi"].items():
        fuori.append(f"    {chi}, {nome}: {numeri(conti['tutti'])}")
        fuori.extend(f"      {quali}: {numeri(conto)}" for quali, conto in conti.items()
                     if quali != "tutti")
    return fuori


__all__ = [
    "CON",
    "DISTANZA",
    "DUE_SENSI",
    "INTERA",
    "MISURATO",
    "MODI",
    "PROVA",
    "SCELTA",
    "SENZA",
    "VERSIONE",
    "VICINO",
    "controprove",
    "coppie",
    "di_solito",
    "fondi",
    "pesi",
    "quanto_ci_si_fida",
    "righe",
    "scegli_le_varianti",
    "tratti",
    "unisci",
    "variante",
    "varianti",
]
