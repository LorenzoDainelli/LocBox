from __future__ import annotations

DUE_PEZZI = "due_pezzi"
VERSIONE = "1"
PUNTI = 5
CONTIENE = 0.85
PIU_GRANDE = 1.15
QUASI_TUTTO = 0.6
PEZZO_MINIMO = 0.05
SOTTILE = 0.03
LATO_DEI_PUNTI = 256


def punti_dentro(sagoma, quanti: int = PUNTI) -> list[tuple[float, float]]:
    import cv2
    import numpy

    piena = numpy.asarray(sagoma, dtype=numpy.uint8)
    if not piena.any():
        return []
    alta, larga = piena.shape
    quanto = min(1.0, LATO_DEI_PUNTI / max(alta, larga))
    piccola = cv2.resize(piena * 255, (max(1, round(larga * quanto)), max(1, round(alta * quanto))),
                         interpolation=cv2.INTER_AREA) >= 128
    if not piccola.any():
        piccola, quanto = piena > 0, 1.0
    orlata = cv2.copyMakeBorder(piccola.astype(numpy.uint8), 1, 1, 1, 1, cv2.BORDER_CONSTANT)
    fondo = cv2.distanceTransform(orlata, cv2.DIST_L2, 5)[1:-1, 1:-1]
    righe, colonne = numpy.nonzero(fondo >= 0.35 * fondo.max())
    primo = int(numpy.argmax(fondo[righe, colonne]))
    presi = [primo]
    lontano = numpy.hypot(righe - righe[primo], colonne - colonne[primo])
    while len(presi) < min(quanti, len(righe)):
        prossimo = int(numpy.argmax(lontano))
        if lontano[prossimo] < 2:
            break
        presi.append(prossimo)
        lontano = numpy.minimum(lontano, numpy.hypot(righe - righe[prossimo],
                                                     colonne - colonne[prossimo]))
    return [((float(colonne[n]) + 0.5) / piccola.shape[1],
             (float(righe[n]) + 0.5) / piccola.shape[0]) for n in presi]


def l_intero(sagoma, candidati: list[tuple]):
    import numpy

    piena = numpy.asarray(sagoma, dtype=bool)
    area = int(piena.sum())
    migliore, voto = None, None
    for maschera, punteggio in candidati:
        altra = numpy.asarray(maschera, dtype=bool)
        sua = int(altra.sum())
        if not PIU_GRANDE * area <= sua <= QUASI_TUTTO * altra.size:
            continue
        if int((altra & piena).sum()) < CONTIENE * area:
            continue
        if voto is None or punteggio > voto:
            migliore, voto = altra, punteggio
    return migliore


def il_resto(sagoma, *larghe):
    import cv2
    import numpy

    piena = numpy.asarray(sagoma, dtype=bool)
    area = int(piena.sum())
    if not area:
        return None
    fuori = numpy.zeros_like(piena)
    for larga in larghe:
        if larga is None:
            continue
        altra = numpy.asarray(larga, dtype=bool)
        if int((altra & piena).sum()) >= CONTIENE * area:
            fuori |= altra
    fuori &= ~piena
    raggio = max(1, round(SOTTILE * area ** 0.5))
    disco = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * raggio + 1, 2 * raggio + 1))
    fuori = cv2.morphologyEx(fuori.astype(numpy.uint8), cv2.MORPH_OPEN, disco).astype(bool)
    quante, etichette, misure, _ = cv2.connectedComponentsWithStats(fuori.astype(numpy.uint8),
                                                                    connectivity=8)
    if quante < 2:
        return None
    grandi = numpy.zeros(quante, dtype=bool)
    aree = misure[1:, cv2.CC_STAT_AREA]
    grandi[1:] = aree >= max(PEZZO_MINIMO * area / 2, 0.1 * aree.max())
    fuori = grandi[etichette]
    return fuori if int(fuori.sum()) >= PEZZO_MINIMO * area else None


def solo_uno_per_punto(modello, acceso: bool):
    prima = getattr(modello, "non_overlap_masks_for_mem_enc", None)
    if prima is not None:
        modello.non_overlap_masks_for_mem_enc = acceso
    return prima


__all__ = ["DUE_PEZZI", "VERSIONE", "il_resto", "l_intero", "punti_dentro",
           "solo_uno_per_punto"]
