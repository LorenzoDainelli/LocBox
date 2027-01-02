from __future__ import annotations

import contextlib
import hashlib
import io
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from officina.sicuro.dall_archivio import InMemoria
from officina.snap import cuciture, esportazione
from officina.snap.esportazione import Snap

STESSA_FORMA = 0.15
INSIEME = 4


class Fermato(Exception):
    pass


@dataclass
class Piano:
    snap: list[Snap]
    copie: int = 0
    strati_soli: int = 0
    guasti: list[str] = field(default_factory=list)
    impronte: dict[int, str] = field(default_factory=dict)
    visti: dict[int, cuciture.Visto] = field(default_factory=dict)
    lettura: dict[str, int] = field(default_factory=dict)

    def conti(self) -> dict[str, int]:
        return {"snap": len(self.snap), "foto": sum(not s.e_video for s in self.snap),
                "video": sum(s.e_video for s in self.snap),
                "uniti": sum(len(s.pezzi) > 1 for s in self.snap),
                "con la scritta": sum(bool(s.strati) for s in self.snap),
                "da guardare": sum(bool(s.dubbi) for s in self.snap),
                "copie tolte": self.copie, "scritte senza snap": self.strati_soli}


def nome_di(snap: Snap, presi: set[str]) -> str:
    quando = datetime.fromtimestamp(snap.quando, timezone.utc).astimezone().strftime(
        "%Y-%m-%d_%H.%M.%S")
    tipo = ".mp4" if len(snap.pezzi) > 1 else snap.pezzi[0].tipo
    if snap.strati and not snap.e_video:
        tipo = ".png"
    gambo, n = f"Snapchat-{quando}", 1
    while gambo in presi:
        n += 1
        gambo = f"Snapchat-{quando} ({n})"
    presi.add(gambo)
    return gambo + tipo


def progetta(strade: list[Path], al_passo: Callable[[int, int], None] = lambda fatti, tutti: None,
             guarda_uno: Callable[[Snap, bytes, str], None] = lambda snap, dati, segno: None,
             basta: Callable[[], bool] = lambda: False) -> Piano:
    lettura: dict[str, int] = {}
    snap, soli = esportazione.metti_gli_strati(esportazione.leggi(strade, lettura))
    visti: dict[int, cuciture.Visto] = {}
    impronte: dict[int, str] = {}
    guasti: list[str] = []
    mio = threading.local()
    tutti_aperti: list[dict] = []

    def uno_solo(uno: Snap) -> None:
        if basta():
            return
        if not hasattr(mio, "aperti"):
            mio.aperti = {}
            tutti_aperti.append(mio.aperti)
        pezzo = uno.pezzi[0]
        try:
            dati = pezzo.byte(mio.aperti)
        except esportazione.ROTTO_NELLO_ZIP:
            guasti.append(pezzo.nome)
            uno.dubbi.append("non si legge")
            impronte[id(uno)] = hashlib.blake2b(f"{pezzo.dove}/{pezzo.nome}".encode(),
                                                digest_size=16).hexdigest()
            return
        impronte[id(uno)] = hashlib.blake2b(dati, digest_size=16).hexdigest()
        if uno.e_video:
            visto = cuciture.guarda(InMemoria(dati))
            if visto is None:
                guasti.append(pezzo.nome)
                uno.dubbi.append("non si legge")
            else:
                visti[id(uno)] = visto
        guarda_uno(uno, dati, impronte[id(uno)])

    try:
        with ThreadPoolExecutor(INSIEME, thread_name_prefix="snap") as aiutanti:
            for n, _ in enumerate(aiutanti.map(uno_solo, snap), 1):
                al_passo(n, len(snap))
    finally:
        for aperti in tutti_aperti:
            for chiuso in aperti.values():
                chiuso.close()
    if basta():
        raise Fermato
    tenuti, copie = cuciture.senza_copie(snap, visti, impronte)
    return Piano(cuciture.cuci(tenuti, visti), copie, len(soli), guasti,
                 {id(s.pezzi[0]): impronte[id(s)] for s in snap},
                 {id(s.pezzi[0]): visti[id(s)] for s in snap if id(s) in visti}, lettura)


def _sopra(strato: bytes, larga: int, alta: int):
    from PIL import Image

    with Image.open(io.BytesIO(strato)) as letto:
        sopra = letto.convert("RGBA")
    forma, sua = larga / alta, sopra.width / sopra.height
    if abs(forma / sua - 1) <= STESSA_FORMA:
        return sopra.convert("RGBa").resize((larga, alta), Image.Resampling.LANCZOS)
    return None


def la_scritta_ci_sta(strato: bytes, larga: int, alta: int) -> bool:
    return _sopra(strato, larga, alta) is not None


def con_la_scritta(immagine, strato: bytes):
    from PIL import Image, ImageChops

    sopra = _sopra(strato, *immagine.size)
    if sopra is None:
        return None
    resta = ImageChops.invert(sopra.getchannel("a"))
    return Image.merge("RGB", [
        ImageChops.add(ImageChops.multiply(f, resta), s) for f, s in
        zip(immagine.convert("RGB").split(), sopra.split()[:3], strict=True)])


def _foto_con_la_scritta(base: Path, strato: bytes, verso: Path) -> bool:
    from PIL import Image, ImageOps

    with Image.open(base) as letta:
        profilo = letta.info.get("icc_profile")
        fatta = con_la_scritta(ImageOps.exif_transpose(letta), strato)
    if fatta is None:
        return False
    fatta.save(verso, "PNG", **({"icc_profile": profilo} if profilo else {}))
    return True


def _video_rifatto(base: Path, strato: bytes | None, verso: Path) -> bool:
    import numpy

    from officina.miglioria import video

    piano = video.guarda(base)
    larga, alta = piano.larghezza // 2 * 2, piano.altezza // 2 * 2
    sopra = _sopra(strato, larga, alta) if strato else None
    if strato and sopra is None:
        return False
    colori = resta = None
    if sopra is not None:
        numeri = numpy.asarray(sopra, dtype=numpy.float32)
        colori, resta = numeri[..., :3], 1 - numeri[..., 3:] / 255

    def trasforma(quadri):
        for quadro in quadri:
            tagliato = numpy.asarray(quadro)[:alta, :larga]
            if colori is None:
                yield numpy.ascontiguousarray(tagliato)
                continue
            yield numpy.clip(tagliato * resta + colori + 0.5, 0, 255).astype(numpy.uint8)

    video.lavora(base, verso, larga, alta, trasforma)
    return True


def prepara(snap: Snap, verso: Path, lavoro: Path) -> dict:
    lavoro.mkdir(parents=True, exist_ok=True)
    verso.parent.mkdir(parents=True, exist_ok=True)
    mezzo = verso.with_name(f"~{verso.name}")
    usati: list[Path] = []
    try:
        basi = [p.porta(lavoro / f"p{n}{p.tipo}") for n, p in enumerate(snap.pezzi)]
        usati += basi
        strati = {n: p.byte() for n, p in snap.strati.items()}
        rifatto = False
        if not snap.e_video:
            rifatto = bool(strati) and _foto_con_la_scritta(basi[0], strati[0], mezzo)
            if strati and not rifatto:
                return {"fatto": False, "perche": "scritta"}
        elif strati or len(basi) > 1 and not cuciture.si_attaccano(basi):
            rifatte = []
            for n, base in enumerate(basi):
                nuova = lavoro / f"r{n}.mp4"
                usati.append(nuova)
                if not _video_rifatto(base, strati.get(n), nuova):
                    return {"fatto": False, "perche": "scritta"}
                rifatte.append(nuova)
            basi, rifatto = rifatte, True
            if len(basi) > 1 and not cuciture.si_attaccano(basi):
                return {"fatto": False, "perche": "pezzi"}
        if len(basi) > 1:
            cuciture.attacca(basi, mezzo)
        elif snap.e_video or not rifatto:
            basi[0].replace(mezzo)
        mezzo.replace(verso)
        return {"fatto": True, "rifatto": rifatto}
    finally:
        for avanzo in (*usati, mezzo):
            with contextlib.suppress(OSError):
                avanzo.unlink(missing_ok=True)


__all__ = ["Fermato", "Piano", "con_la_scritta", "la_scritta_ci_sta", "nome_di", "prepara", "progetta"]
