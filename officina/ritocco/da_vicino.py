from __future__ import annotations

import io
import statistics

from PIL import Image

from officina.immagini import fotogrammi
from officina.ritocco import maschere
from officina.sicuro.dall_archivio import apri_av, per_av

DA_VICINO = "da_vicino"
VERSIONE = "3"
LATO = 1008
QUALITA = 92
CONTORNI = (3.0, 2.2, 1.6)
BASTA = 0.6
MINIMA = 0.15
ORLO = 1.2
TROPPO_GRANDE = 3.0
BRICIOLA = 0.05
AL_MASSIMO = 3.0
SCUOTE = 3
PRIMA_E_DOPO = 15
LISCIA = 7
SI_ALLARGA_OGNI = 10
NON_SERVE = 0.8


def _riquadro(dati: bytes, larga: int, alta: int) -> tuple[float, float, float] | None:
    import cv2
    import numpy

    pezzo = maschere.apri(dati) if dati else None
    if pezzo is None:
        return None
    quanti, _, misure, _ = cv2.connectedComponentsWithStats(
        pezzo.maschera.astype(numpy.uint8), connectivity=8)
    if quanti < 2:
        return None
    misure = misure[1:]
    grossi = misure[misure[:, 4] >= BRICIOLA * misure[:, 4].max()]
    x0, y0 = grossi[:, 0].min(), grossi[:, 1].min()
    x1 = (grossi[:, 0] + grossi[:, 2]).max()
    y1 = (grossi[:, 1] + grossi[:, 3]).max()
    sx, sy = larga / pezzo.larghezza, alta / pezzo.altezza
    return (float((pezzo.x + (x0 + x1) / 2) * sx), float((pezzo.y + (y0 + y1) / 2) * sy),
            float(max((x1 - x0) * sx, (y1 - y0) * sy)))


def _riquadri(note: dict[int, bytes], trovate: dict[int, bytes], larga: int,
              alta: int) -> dict[int, tuple[float, float, float]]:
    fuori = {f: r for f, dati in note.items()
             if (r := _riquadro(dati, larga, alta)) is not None}
    if not fuori:
        return {}
    limite = TROPPO_GRANDE * max(r[2] for r in fuori.values())
    for f, dati in trovate.items():
        visto = _riquadro(dati, larga, alta) if f not in note else None
        if visto is not None and visto[2] <= limite:
            fuori[f] = visto
    return fuori


def _fra(ordine: list[int], valori: dict[int, tuple], quanti: int) -> list[tuple]:
    fuori, posto = [], 0
    for f in range(quanti):
        while posto < len(ordine) and ordine[posto] < f:
            posto += 1
        prima = ordine[posto - 1] if posto else None
        dopo = ordine[posto] if posto < len(ordine) else None
        if dopo == f or prima is None:
            fuori.append((*valori[dopo], dopo - f))
        elif dopo is None:
            fuori.append((*valori[prima], f - prima))
        else:
            parte = (f - prima) / (dopo - prima)
            fuori.append((*(a * (1 - parte) + b * parte
                            for a, b in zip(valori[prima], valori[dopo], strict=True)),
                          min(f - prima, dopo - f)))
    return fuori


def _intorno(valori: list[float], quanto: int, come) -> list[float]:
    return [come(valori[max(0, n - quanto):n + quanto + 1]) for n in range(len(valori))]


def finestre(note: dict[int, bytes], trovate: dict[int, bytes], quanti: int, larga: int,
             alta: int) -> list[tuple[float, float, float]] | None:
    lungo = float(max(larga, alta))
    fuori = None
    for contorno in CONTORNI:
        fuori = _finestre(note, trovate, quanti, larga, alta, contorno)
        if fuori is None:
            return None
        if statistics.median(v[2] for v in fuori) <= BASTA * lungo:
            return fuori
    return fuori if statistics.median(v[2] for v in fuori) < NON_SERVE * lungo else None


def quanto_e_grande(note: dict[int, bytes], larga: int, alta: int) -> dict[str, float]:
    riquadri = _riquadri(note, {}, larga, alta)
    if not riquadri:
        return {}
    pieni = []
    for f in riquadri:
        piena = maschere.intera(maschere.apri(note[f]))
        righe, colonne = piena.any(1).nonzero()[0], piena.any(0).nonzero()[0]
        if len(righe) and len(colonne):
            pieni.append(float(piena.sum()) / ((righe[-1] - righe[0] + 1)
                                               * (colonne[-1] - colonne[0] + 1)))
    return {"lato dell'oggetto": round(statistics.median(v[2] for v in riquadri.values())
                                       / max(larga, alta), 3),
            "riquadro pieno": round(statistics.median(pieni), 3) if pieni else 0.0}


def _finestre(note: dict[int, bytes], trovate: dict[int, bytes], quanti: int, larga: int,
              alta: int, contorno: float) -> list[tuple[float, float, float]] | None:
    riquadri = _riquadri(note, trovate, larga, alta)
    if not riquadri or quanti <= 0:
        return None
    lungo = float(max(larga, alta))
    tutti = _fra(sorted(riquadri), riquadri, quanti)
    centri = [_intorno(_intorno([v[asse] for v in tutti], SCUOTE, statistics.median),
                       LISCIA, statistics.fmean) for asse in (0, 1)]
    grandi = [v[2] * contorno * min(AL_MASSIMO, 1 + v[3] / SI_ALLARGA_OGNI) for v in tutti]
    lati = _intorno(_intorno(grandi, PRIMA_E_DOPO, max), LISCIA, statistics.fmean)
    fuori = []
    for f, (x, y, lato) in enumerate(zip(*centri, lati, strict=True)):
        if f in riquadri:
            suo_x, suo_y, suo = riquadri[f]
            lato = max(lato, 2 * max(abs(suo_x - x), abs(suo_y - y)) + ORLO * suo)
        lato = min(lungo, max(MINIMA * lungo, lato))
        fuori.append((*(round((dim - lato) / 2 if lato >= dim
                              else min(max(0.0, centro - lato / 2), dim - lato), 2)
                        for centro, dim in ((x, larga), (y, alta))), round(lato, 2)))
    return fuori


def quanto_ingrandisce(quali: list[tuple], larga: int, alta: int) -> float:
    return round(max(larga, alta) / statistics.median(v[2] for v in quali), 2)


def come_sono(quali: list[tuple], note: dict[int, bytes], trovate: dict[int, bytes],
              larga: int, alta: int) -> dict[str, float]:
    riquadri = _riquadri(note, trovate, larga, alta)
    lati = sorted(v[2] / max(larga, alta) for v in quali)
    piene = [f for f, dati in trovate.items() if dati and f not in note]
    return {"finestra di mezzo": round(statistics.median(lati), 3),
            "la più stretta": round(lati[0], 3), "la più larga": round(lati[-1], 3),
            "sagome seguite": len(riquadri),
            "scartate perché enormi": sum(f not in riquadri for f in piene),
            "buco più lungo": max(v[3] for v in _fra(sorted(riquadri), riquadri, len(quali)))}


def _sposta(piena, scala: float, dx: float, dy: float, misura: tuple[int, int]):
    import cv2
    import numpy

    righe = numpy.float64([[scala, 0, (dx + 0.5) * scala - 0.5],
                           [0, scala, (dy + 0.5) * scala - 0.5]])
    return cv2.warpAffine(piena.astype(numpy.uint8) * 255, righe, misura,
                          flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT) >= 128


def avvicina(piena, finestra: tuple):
    if piena is None:
        return None
    x, y, lato = finestra
    return _sposta(piena, LATO / lato, -x, -y, (LATO, LATO))


def allontana(dati: bytes, finestra: tuple, larga: int, alta: int) -> bytes:
    pezzo = maschere.apri(dati) if dati else None
    if pezzo is None:
        return b""
    x, y, lato = finestra
    scala = LATO / lato
    piena = _sposta(maschere.intera(pezzo), 1 / scala, x * scala, y * scala, (larga, alta))
    return maschere.comprimi(piena, (0, 0), larga, alta)


class DaVicino:

    def __init__(self, filmato, percorso, quali: list, fermati=lambda: False, al_passo=None):
        from officina.ritocco.filmato import Fermato

        self.filmato = filmato
        self.finestre = [tuple(v) for v in quali]
        if len(self.finestre) != filmato.quanti:
            raise ValueError
        self.quanti = filmato.quanti
        self.larghezza = self.altezza = LATO
        self.istanti = list(filmato.istanti)
        self._quadri: list[bytes] = []
        av = fotogrammi.decodificatore()
        with per_av(percorso) as sorgente, apri_av(av, sorgente) as contenitore:
            for quadro in contenitore.decode(fotogrammi._la_traccia(contenitore)):
                if fermati():
                    raise Fermato()
                if len(self._quadri) == self.quanti:
                    raise ValueError
                self._quadri.append(self._ritaglia(
                    fotogrammi._quadro_a_immagine(quadro, None).convert("RGB")))
                if al_passo is not None:
                    al_passo(len(self._quadri), self.quanti)
        if len(self._quadri) != self.quanti:
            raise ValueError

    def _ritaglia(self, immagine) -> bytes:
        x, y, lato = self.finestre[len(self._quadri)]
        sx = immagine.width / self.filmato.larghezza
        sy = immagine.height / self.filmato.altezza
        tagliata = immagine.crop((round(x * sx), round(y * sy), round((x + lato) * sx),
                                  round((y + lato) * sy)))
        scritto = io.BytesIO()
        tagliata.resize((LATO, LATO), Image.Resampling.LANCZOS).save(
            scritto, "JPEG", quality=QUALITA, subsampling=0)
        return scritto.getvalue()

    def quadro(self, indice: int) -> Image.Image:
        with Image.open(io.BytesIO(self._quadri[indice])) as immagine:
            return immagine.convert("RGB")


def segno(quali: list) -> str:
    import hashlib

    return hashlib.sha256(repr([tuple(v) for v in quali]).encode("ascii")).hexdigest()[:16]


__all__ = ["DA_VICINO", "VERSIONE", "DaVicino", "allontana", "avvicina", "come_sono", "finestre",
           "quanto_e_grande", "quanto_ingrandisce", "segno"]
