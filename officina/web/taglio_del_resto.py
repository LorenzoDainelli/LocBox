from __future__ import annotations

from officina.ritocco import due_pezzi, maschere

VERSIONE = "1"
STACCO = 0.06
SERVE = 0.1
GROSSO, DOVE_SERVE, TUTTI_E_DUE = "grosso", "dove_serve", "grosso_dove_serve"
MODI = (GROSSO, DOVE_SERVE, TUTTI_E_DUE)


def stacca(resto, sagoma):
    import cv2
    import numpy

    piena = numpy.asarray(sagoma, dtype=bool)
    area = int(piena.sum())
    if resto is None or not area:
        return None
    lontano = cv2.distanceTransform((~piena).astype(numpy.uint8), cv2.DIST_L2, 5)
    fuori = numpy.asarray(resto, dtype=bool) & (lontano > max(1.0, STACCO * area ** 0.5))
    return fuori if int(fuori.sum()) >= due_pezzi.PEZZO_MINIMO * area else None


def solo_il_grosso(tolto, area: int):
    import cv2
    import numpy

    tolto = numpy.asarray(tolto, dtype=bool)
    if not tolto.any():
        return tolto
    raggio = max(1.0, due_pezzi.SOTTILE * area ** 0.5)
    orlato = cv2.copyMakeBorder(tolto.astype(numpy.uint8), 1, 1, 1, 1, cv2.BORDER_CONSTANT)
    cuore = cv2.distanceTransform(orlato, cv2.DIST_L2, 5) > raggio
    if not cuore.any():
        return numpy.zeros_like(tolto)
    vicino = cv2.distanceTransform((~cuore).astype(numpy.uint8), cv2.DIST_L2, 5) <= raggio
    return vicino[1:-1, 1:-1] & tolto


def taglia(base: bytes | None, due: bytes | None) -> bytes | None:
    sua, altra = (maschere.apri(dati) if dati else None for dati in (base, due))
    if sua is None or altra is None or not altra.maschera.any():
        return base
    altra = maschere.per_misura(altra, sua.larghezza, sua.altezza)
    alta, larga = sua.maschera.shape
    limitata = maschere.intera(altra)[sua.y:sua.y + alta, sua.x:sua.x + larga]
    via = solo_il_grosso(sua.maschera & ~limitata, int(altra.maschera.sum()))
    if not via.any():
        return base
    return maschere.comprimi(sua.maschera & ~via, (sua.x, sua.y), sua.larghezza, sua.altezza)


def dove_serve(resti: list) -> set[int]:
    return {int(f) for f, quanto in resti if quanto >= SERVE}


def unisci(modo: str, base: dict[int, bytes], due: dict[int, bytes], letti: list[int],
           vicina, serve: set[int], controlla=lambda: None,
           tagliate: dict[int, bytes] | None = None) -> dict[int, bytes]:
    fuori = {}
    tagliate = {} if tagliate is None else tagliate
    for f in letti:
        controlla()
        if modo != GROSSO and vicina(f) not in serve:
            fuori[f] = base.get(f)
        elif modo == DOVE_SERVE:
            fuori[f] = due.get(f)
        else:
            if f not in tagliate:
                tagliate[f] = taglia(base.get(f), due.get(f))
            fuori[f] = tagliate[f]
    return fuori


__all__ = ["DOVE_SERVE", "GROSSO", "MODI", "SERVE", "STACCO", "TUTTI_E_DUE", "VERSIONE",
           "dove_serve", "solo_il_grosso", "stacca", "taglia", "unisci"]
