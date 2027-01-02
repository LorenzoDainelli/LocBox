from __future__ import annotations

VERSIONE = "1"
LATO = 640
RITOCCO = 6.0
LISCIA = 3.0


def grigio(immagine, lato: int = LATO):
    import cv2
    import numpy

    quadro = numpy.asarray(immagine)
    if quadro.ndim == 3:
        quadro = cv2.cvtColor(quadro, cv2.COLOR_RGB2GRAY)
    alta, larga = quadro.shape
    quanto = min(1.0, lato / max(alta, larga))
    misura = max(16, round(larga * quanto)), max(16, round(alta * quanto))
    return cv2.resize(quadro, misura, interpolation=cv2.INTER_AREA)


def _pari_luce(quadro):
    import cv2

    return cv2.createCLAHE(2.0, (8, 8)).apply(quadro)


def _sposta(mappa, moto, base):
    import cv2

    return cv2.remap(mappa, base + moto, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


class Portatore:
    def __init__(self, nota):
        import cv2
        import numpy

        alta, larga = nota.shape
        self.nota = self.prima = _pari_luce(nota)
        self.base = numpy.dstack(numpy.meshgrid(numpy.arange(larga, dtype=numpy.float32),
                                                numpy.arange(alta, dtype=numpy.float32)))
        self.mappa = self.base.copy()
        self._moto = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)

    def avanti(self, quadro):
        import cv2
        import numpy

        adesso = _pari_luce(quadro)
        self.mappa = _sposta(self.mappa, self._moto.calc(adesso, self.prima, None), self.base)
        vista = cv2.remap(self.nota, self.mappa, None, cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REPLICATE)
        resto = cv2.GaussianBlur(self._moto.calc(adesso, vista, None), (0, 0), LISCIA)
        lungo = numpy.linalg.norm(resto, axis=2, keepdims=True)
        resto *= numpy.clip(2.0 - lungo / RITOCCO, 0.0, 1.0)
        self.mappa = _sposta(self.mappa, resto, self.base)
        self.prima = adesso
        return self.mappa


def portata(sagoma, mappa):
    import cv2
    import numpy

    alta, larga = mappa.shape[:2]
    piena = cv2.resize(numpy.asarray(sagoma, dtype=numpy.float32), (larga, alta),
                       interpolation=cv2.INTER_AREA)
    return cv2.remap(piena, mappa, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT) >= 0.5


__all__ = ["VERSIONE", "Portatore", "grigio", "portata"]
