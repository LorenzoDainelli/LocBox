from __future__ import annotations

import io
from collections.abc import Callable
from dataclasses import dataclass

from PIL import Image, ImageOps

from officina.snap.esportazione import Snap

LATO = 32
UGUALE = 0.97
SIMILE = 0.90
FINE = 96
QUADRO = 8
UGUALE_DA_VICINO = 0.985
SIMILE_DA_VICINO = 0.80
DIVERSO_IN_UN_PUNTO = 14.0
QUANTI_DA_VICINO = 6
FASCE = 3
SENZA_LA_SCRITTA = 0.95
RIGHE_DELLA_SCRITTA = 3
PIATTA = 12.0
DURATA_LARGA = 0.6
PER_PEZZO = 0.2
LATO_DELLA_COPERTINA = 640
SICURO, FORSE = "sicuro", "forse"


@dataclass(frozen=True)
class Riscontro:
    scatto_id: int
    quanto: float
    come: str


class Archiviati:

    def __init__(self, voci: list[tuple[int, str, int | None, Image.Image]]):
        import numpy

        self.scatti = [v[0] for v in voci]
        self.video = numpy.array([v[1] == "video" for v in voci], dtype=bool)
        self.durate = numpy.array([(v[2] or 0) / 1000 for v in voci], dtype=numpy.float64)
        self.tele = (numpy.stack([_tela(v[3])[0] for v in voci]) if voci
                     else numpy.zeros((0, LATO * LATO), numpy.float32))
        self.fasce = _a_fasce(self.tele)
        self.da_vicino = [numpy.asarray(_grigia(v[3], FINE), dtype=numpy.uint8) for v in voci]

    def cerca(self, immagine: Image.Image, durata: float | None = None,
              pezzi: int = 1) -> Riscontro | None:
        import numpy

        if not self.scatti:
            return None
        tela, mossa = _tela(immagine)
        quanto = self.tele @ tela
        quanto[self.video != (durata is not None)] = -1.0
        vicina = numpy.asarray(_grigia(immagine, FINE), dtype=numpy.float32)
        lunga = (numpy.abs(self.durate - durata) <= DURATA_LARGA + PER_PEZZO * (pezzi - 1)
                 if durata is not None else numpy.ones(len(self.scatti), dtype=bool))
        trovati = []
        a_fasce = numpy.sort(numpy.stack([
            sue @ mia[0] for sue, mia in zip(self.fasce, _a_fasce(tela[None]), strict=True)]),
            axis=0)[1]
        a_fasce[quanto == -1.0] = -1.0
        migliore = numpy.maximum(quanto, a_fasce)
        for n in numpy.argsort(-migliore)[:QUANTI_DA_VICINO]:
            if migliore[n] < SIMILE:
                break
            uguale, punto = _da_vicino(vicina, self.da_vicino[n])
            certo = bool(lunga[n] and quanto[n] >= UGUALE and mossa >= PIATTA
                         and uguale >= UGUALE_DA_VICINO and punto <= DIVERSO_IN_UN_PUNTO)
            if not certo:
                uguale = max(uguale, _senza_le_righe_peggiori(vicina, self.da_vicino[n]))
            if certo or uguale >= SIMILE_DA_VICINO:
                trovati.append((certo, bool(lunga[n]), uguale, int(n)))
        if not trovati:
            return None
        certo, _, uguale, n = max(trovati)
        return Riscontro(self.scatti[n], round(uguale, 3), SICURO if certo else FORSE)


def uno_a_uno(trovati: dict[int, Riscontro]) -> dict[int, Riscontro]:
    primi: dict[int, int] = {}
    for chi, suo in sorted(trovati.items(), key=lambda v: -v[1].quanto):
        if suo.come == SICURO:
            primi.setdefault(suo.scatto_id, chi)
    return {chi: suo if suo.come == FORSE or primi[suo.scatto_id] == chi
            else Riscontro(suo.scatto_id, suo.quanto, FORSE) for chi, suo in trovati.items()}


def _grigia(immagine: Image.Image, lato: int) -> Image.Image:
    return immagine.convert("L").resize((lato, lato), Image.Resampling.BOX)


def _da_vicino(una, altra) -> tuple[float, float]:
    import numpy

    altra = altra.astype(numpy.float32)
    a, b = una - una.mean(), altra - altra.mean()
    larghe = float((a * a).sum()), float((b * b).sum())
    if min(larghe) <= 0:
        return 0.0, 255.0
    insieme = float((a * b).sum())
    resto = numpy.abs(a - b * (insieme / larghe[1]))
    lati = FINE // QUADRO
    punto = resto.reshape(lati, QUADRO, lati, QUADRO).mean(axis=(1, 3)).max()
    return insieme / (larghe[0] * larghe[1]) ** 0.5, float(punto)


def _senza_le_righe_peggiori(una, altra) -> float:
    import numpy

    righe = FINE // QUADRO
    una, altra = una.reshape(righe, -1), altra.astype(numpy.float32).reshape(righe, -1)
    male = numpy.abs(una - altra).mean(axis=1)
    buone = numpy.argsort(male)[:righe - RIGHE_DELLA_SCRITTA]
    a, b = una[buone] - una[buone].mean(), altra[buone] - altra[buone].mean()
    sotto = float((a * a).sum() * (b * b).sum()) ** 0.5
    quanto = float((a * b).sum()) / sotto if sotto > 0 else 0.0
    return quanto if quanto >= SENZA_LA_SCRITTA else 0.0


def _a_fasce(tele) -> list:
    import numpy

    fuori = []
    for parte in numpy.array_split(tele, FASCE, axis=1):
        centrata = parte - parte.mean(axis=1, keepdims=True)
        lunga = numpy.sqrt((centrata * centrata).sum(axis=1, keepdims=True))
        fuori.append(centrata / numpy.maximum(lunga, 1e-6))
    return fuori


def _tela(immagine: Image.Image):
    import numpy

    piccola = numpy.asarray(_grigia(immagine, LATO), dtype=numpy.float32).reshape(-1)
    mossa = float(piccola.std())
    piccola = piccola - piccola.mean()
    lunga = float((piccola * piccola).sum()) ** 0.5
    return piccola / lunga if lunga > 0 else piccola, mossa


def leggi(archivio, al_passo: Callable[[int, int], None] = lambda fatti, tutti: None,
          guasto: Callable[[Exception], None] = lambda errore: None) -> Archiviati:
    from officina.importazione import miniature

    with archivio.lettura() as connessione:
        righe = list(connessione.execute(
            "SELECT f.id, f.impronta, f.genere, f.durata_ms, f.miniatura, f.scatto_id "
            "FROM file_media f JOIN scatti s ON s.id = f.scatto_id "
            "WHERE f.ruolo = 'principale' ORDER BY f.id"))
    voci = []
    for n, riga in enumerate(righe, 1):
        try:
            dati = archivio.leggi_miniatura(riga["miniatura"]) if riga["miniatura"] else None
            if not dati:
                nome = miniature.per_file(archivio, riga, anche_dall_archivio=True)
                dati = archivio.leggi_miniatura(nome) if nome else None
            if dati:
                with Image.open(io.BytesIO(dati)) as immagine:
                    voci.append((int(riga["scatto_id"]), riga["genere"], riga["durata_ms"],
                                 immagine.convert("L")))
        except Exception as errore:                     # noqa: BLE001
            guasto(errore)
        al_passo(n, len(righe))
    return Archiviati(voci)


def piccola(immagine: Image.Image) -> Image.Image:
    return _grigia(immagine, FINE * 2)


def come_si_vede(snap: Snap, primo) -> Image.Image | None:
    from officina.immagini import colori_video, fotogrammi
    from officina.sicuro.dall_archivio import in_lettura
    from officina.snap.prepara import con_la_scritta

    if snap.e_video:
        immagine = fotogrammi.copertina(primo, LATO_DELLA_COPERTINA, scansa_il_buio=True,
                                        resa=colori_video.FINESTRA)
    else:
        with in_lettura(primo) as letto, Image.open(letto) as aperta:
            aperta.draft("RGB", (LATO_DELLA_COPERTINA, LATO_DELLA_COPERTINA))
            immagine = ImageOps.exif_transpose(aperta).convert("RGB")
        immagine.thumbnail((LATO_DELLA_COPERTINA, LATO_DELLA_COPERTINA), Image.Resampling.LANCZOS)
    if immagine is not None and 0 in snap.strati:
        return con_la_scritta(immagine, snap.strati[0].byte()) or immagine
    return immagine
