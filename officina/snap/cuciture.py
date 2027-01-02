from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import BinaryIO

from officina.sicuro.dall_archivio import apri_av, per_av
from officina.snap.esportazione import Snap

PIENO = 9.3
PIENO_AL_MASSIMO = 12.5
FRA_DUE = 12
PRIMA_DEL_TEMPO = 2
PEZZI_AL_MASSIMO = 10
LATO = 64
MOSSO = 3
SICURA = 0.90
FORSE = 0.75
STACCO = 0.03
PIATTA = 6.0
COPIA = 0.97
STESSA_DURATA = 0.15


@dataclass
class Visto:
    durata: float
    misura: tuple[int, int, int]
    suono: bool
    prima: object
    ultima: object


def _impronta(quadro):
    import numpy

    from officina.immagini import fotogrammi

    immagine = fotogrammi._quadro_a_immagine(quadro, None).convert("L")
    return numpy.asarray(immagine.resize((LATO, LATO), 4), dtype=numpy.float32)


def guarda(percorso) -> Visto | None:
    from officina.immagini import fotogrammi

    av = fotogrammi.decodificatore()
    try:
        with per_av(percorso) as sorgente, apri_av(av, sorgente) as dentro:
            traccia = dentro.streams.video[0]
            primo = next(dentro.decode(traccia))
            prima = _impronta(primo)
            misura = (primo.width, primo.height, fotogrammi.verso(primo))
            durata = float(dentro.duration or 0) / 1_000_000
            if traccia.duration:
                durata = float(traccia.duration * traccia.time_base)
            inizio = int(traccia.start_time or 0)
            fine = inizio + int(durata / float(traccia.time_base))
            dentro.seek(max(inizio, fine - 1), stream=traccia, backward=True)
            ultimo = primo
            for quadro in dentro.decode(traccia):
                ultimo = quadro
            return Visto(durata, misura, bool(dentro.streams.audio), prima, _impronta(ultimo))
    except (av.error.FFmpegError, StopIteration, IndexError, ValueError):
        return None


def somiglia(una, altra) -> float:
    a, b = una - una.mean(), altra - altra.mean()
    sotto = float((a * a).sum() * (b * b).sum()) ** 0.5
    return float((a * b).sum()) / sotto if sotto > 0 else 0.0


def _somiglia_mosso(una, altra) -> float:
    lato = len(una)
    migliore = 0.0
    for giu in range(-MOSSO, MOSSO + 1):
        for via in range(-MOSSO, MOSSO + 1):
            qui = una[max(0, giu):lato + min(0, giu), max(0, via):lato + min(0, via)]
            la = altra[max(0, -giu):lato + min(0, -giu), max(0, -via):lato + min(0, -via)]
            migliore = max(migliore, somiglia(qui, la))
    return migliore


def _continua(a: Visto, b: Visto) -> float:
    if min(a.ultima.std(), b.prima.std()) < PIATTA:
        return 0.0
    if abs(float(a.ultima.mean() - b.prima.mean())) > 30:
        return 0.0
    return _somiglia_mosso(a.ultima, b.prima)


def _le_coppie(ordine: list[Snap], visti: dict[int, Visto]) -> list[tuple[float, int, int]]:
    fuori = []
    for n, uno in enumerate(ordine):
        a = visti[id(uno)]
        if not PIENO <= a.durata <= PIENO_AL_MASSIMO:
            continue
        for m in range(len(ordine)):
            scarto = ordine[m].quando - uno.quando
            if m == n or not -PRIMA_DEL_TEMPO <= scarto <= FRA_DUE:
                continue
            b = visti[id(ordine[m])]
            di_chi = {uno.mio, ordine[m].mio} - {None}
            if b.misura != a.misura or b.suono != a.suono or len(di_chi) > 1:
                continue
            quanto = _continua(a, b)
            if quanto >= FORSE:
                fuori.append((quanto, n, m))
    return sorted(fuori, reverse=True)


def _vicini(snap: list[Snap]) -> list[list[Snap]]:
    fuori: list[list[Snap]] = []
    for uno in sorted(snap, key=lambda s: s.quando):
        if fuori and uno.quando - fuori[-1][-1].quando <= FRA_DUE:
            fuori[-1].append(uno)
        else:
            fuori.append([uno])
    return fuori


def _in_fila(ordine: list[Snap],
             visti: dict[int, Visto]) -> tuple[list[list[int]], list[tuple[int, int]]]:
    coppie = _le_coppie(ordine, visti)
    dopo: dict[int, int] = {}
    prima: dict[int, int] = {}
    incerti: list[tuple[int, int]] = []

    def testa(n: int) -> int:
        while n in prima:
            n = prima[n]
        return n

    for quanto, a, b in coppie:
        if a in dopo or b in prima or testa(a) == b:
            continue
        rivali = [q for q, x, y in coppie if (x == a) != (y == b) and x not in dopo
                  and y not in prima and quanto - q < STACCO]
        if quanto < SICURA or rivali:
            incerti.append((a, b))
            continue
        dopo[a], prima[b] = b, a
    file = []
    for n in range(len(ordine)):
        if n in prima:
            continue
        fila = [n]
        while fila[-1] in dopo:
            fila.append(dopo[fila[-1]])
        file += [fila[k:k + PEZZI_AL_MASSIMO] for k in range(0, len(fila), PEZZI_AL_MASSIMO)]
    return file, incerti


def cuci(snap: list[Snap], visti: dict[int, Visto]) -> list[Snap]:
    buoni = [s for s in snap if s.e_video and id(s) in visti and s.pezzi[0].dove == "chat_media"]
    scelti = {id(s) for s in buoni}
    fuori = [s for s in snap if id(s) not in scelti]
    for ordine in _vicini(buoni):
        file, incerti = _in_fila(ordine, visti)
        intere: dict[int, Snap] = {}
        for fila in file:
            loro = [ordine[n] for n in fila]
            intero = Snap([s.pezzi[0] for s in loro],
                          {n: s.strati[0] for n, s in enumerate(loro) if 0 in s.strati},
                          sorted({d for s in loro for d in s.dubbi}))
            intere |= dict.fromkeys(fila, intero)
            fuori.append(intero)
        code = {fila[-1]: len(fila) for fila in file}
        teste = {fila[0]: len(fila) for fila in file}
        for a, b in incerti:
            if intere[a] is intere[b] or a not in code or b not in teste \
                    or code[a] + teste[b] > PEZZI_AL_MASSIMO:
                continue
            intere[a].forse_segue.append(intere[b])
            for uno in (intere[a], intere[b]):
                if "pezzi" not in uno.dubbi:
                    uno.dubbi.append("pezzi")
    return sorted(fuori, key=lambda s: s.quando)


def senza_copie(snap: list[Snap], visti: dict[int, Visto],
                impronte: dict[int, str]) -> tuple[list[Snap], int]:
    tenuti: list[Snap] = []
    gia: set[str] = set()
    al_secondo: dict[int, list[Snap]] = defaultdict(list)

    def grande(s: Snap) -> int:
        visto = visti.get(id(s))
        return visto.misura[0] * visto.misura[1] if visto else 0

    for uno in sorted(snap, key=lambda s: (s.quando, not s.strati, -grande(s), -s.pezzi[0].peso)):
        segno = impronte[id(uno)]
        if uno.strati:
            segno += hashlib.blake2b(uno.strati[0].byte(), digest_size=16).hexdigest()
        if segno in gia:
            continue
        gia.add(segno)
        nuovo = visti.get(id(uno))
        if nuovo is not None and any(
                (altro := visti.get(id(s))) is not None and altro.misura != nuovo.misura
                and abs(altro.durata - nuovo.durata) <= STESSA_DURATA
                and min(somiglia(altro.prima, nuovo.prima),
                        somiglia(altro.ultima, nuovo.ultima)) >= COPIA
                for s in al_secondo[uno.quando]):
            continue
        al_secondo[uno.quando].append(uno)
        tenuti.append(uno)
    return tenuti, len(snap) - len(tenuti)


def _firma(percorso) -> tuple:
    from officina.immagini import fotogrammi

    with per_av(percorso) as sorgente, \
            apri_av(fotogrammi.decodificatore(), sorgente) as dentro:
        verso = fotogrammi.verso(next(dentro.decode(dentro.streams.video[0])))
        return verso, *((t.type, t.codec_context.name, bytes(t.codec_context.extradata or b""),
                      getattr(t.codec_context, "sample_rate", None))
                     for t in dentro.streams if t.type in ("video", "audio"))


def si_attaccano(percorsi: list) -> bool:
    return len({_firma(p) for p in percorsi}) == 1


def attacca(percorsi: list, verso: Path | BinaryIO) -> None:
    from officina.immagini import fotogrammi

    av = fotogrammi.decodificatore()
    arrivo = str(verso) if isinstance(verso, Path) else verso
    with per_av(percorsi[0]) as sorgente, apri_av(av, sorgente) as primo, \
            av.open(arrivo, "w", format="mp4") as fuori:
        uscite = {t.type: fuori.add_stream_from_template(t)
                  for t in (*primo.streams.video[:1], *primo.streams.audio[:1])}
        for nome, uscita in uscite.items():
            uscita.time_base = getattr(primo.streams, nome)[0].time_base
        spostato = Fraction(0)
        ultimo = dict.fromkeys(uscite, None)
        for percorso in percorsi:
            with per_av(percorso) as sorgente, apri_av(av, sorgente) as dentro:
                tracce = {getattr(dentro.streams, n)[0].index: n for n in uscite}
                fine = spostato
                for pacchetto in dentro.demux([dentro.streams[i] for i in tracce]):
                    if pacchetto.dts is None:
                        continue
                    nome = tracce[pacchetto.stream.index]
                    base = Fraction(pacchetto.time_base)
                    sposta = round(spostato / base)
                    lungo = pacchetto.duration or 0
                    if pacchetto.pts is not None:
                        pacchetto.pts += sposta
                        fine = max(fine, (pacchetto.pts + lungo) * base)
                    pacchetto.dts += sposta
                    if ultimo[nome] is not None and pacchetto.dts * base <= ultimo[nome]:
                        manca = int(ultimo[nome] / base) + 1 - pacchetto.dts
                        pacchetto.dts += manca
                        if pacchetto.pts is not None:
                            pacchetto.pts = max(pacchetto.pts, pacchetto.dts)
                    ultimo[nome] = pacchetto.dts * base
                    pacchetto.stream = uscite[nome]
                    fuori.mux(pacchetto)
                spostato = fine
