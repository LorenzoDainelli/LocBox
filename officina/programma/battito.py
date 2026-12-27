from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from officina import registro
from officina.programma import carta

OGNI_QUANTO = 15.0
QUANTI = 12
STORIE = 5
GIGA = 1024 ** 3


def file_del_battito() -> Path:
    return carta.casa() / "ultimo_battito.json"


def file_delle_chiusure() -> Path:
    return carta.casa() / "chiusure_improvvise.json"


def _leggi(percorso: Path, forma: type):
    try:
        dentro = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return forma()
    return dentro if isinstance(dentro, forma) else forma()


def _scrivi(percorso: Path, dati) -> None:
    provvisorio = percorso.with_suffix(".nuovo")
    try:
        with open(provvisorio, "w", encoding="utf-8") as f:
            json.dump(dati, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(provvisorio, percorso)
    except OSError:
        return


def misura() -> dict:
    fuori: dict = {"quando": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        import psutil
    except ImportError:
        return fuori
    try:
        memoria = psutil.virtual_memory()
        fuori.update(libera=round(memoria.available / GIGA, 1),
                     totale=round(memoria.total / GIGA, 1),
                     processore=round(psutil.cpu_percent()))
        mio = psutil.Process()
        pesi = []
        for uno in (mio, *mio.children(recursive=True)):
            try:
                pesi.append(uno.memory_info().rss)
            except psutil.Error:
                continue
        fuori.update(programma=round(sum(pesi) / GIGA, 1), processi=len(pesi))
    except (psutil.Error, OSError):
        return fuori
    return fuori


def _riga(voce: dict) -> str:
    return (f"  {voce.get('quando')} · RAM libera {voce.get('libera', '?')} di "
            f"{voce.get('totale', '?')} GB · processore {voce.get('processore', '?')}% · "
            f"LocBox {voce.get('programma', '?')} GB in {voce.get('processi', '?')} processi")


def resoconto() -> str:
    storie = _leggi(file_delle_chiusure(), list)
    if not storie:
        return "Chiusure improvvise: nessuna, da quando si misura."
    fuori = ["Chiusure improvvise (computer spento di colpo o programma sparito) · ultime misure"]
    for storia in reversed(storie):
        if isinstance(storia, list) and storia:
            fuori += ["  —", *(_riga(voce) for voce in storia if isinstance(voce, dict))]
    return "\n".join(fuori)


class Battito:

    def __init__(self, ogni: float = OGNI_QUANTO, prendi=misura):
        self._ogni, self._prendi = ogni, prendi
        self._fermo = threading.Event()
        self._filo: threading.Thread | None = None

    def parti(self) -> None:
        prima = _leggi(file_del_battito(), list)
        if prima:
            storie = _leggi(file_delle_chiusure(), list)
            _scrivi(file_delle_chiusure(), [*storie, prima][-STORIE:])
            registro.avviso("programma.chiuso_di_colpo")
        self._filo = threading.Thread(target=self._batti, name="battito", daemon=True)
        self._filo.start()

    def _batti(self) -> None:
        misure: list[dict] = []
        while True:
            misure = [*misure, self._prendi()][-QUANTI:]
            _scrivi(file_del_battito(), misure)
            if self._fermo.wait(self._ogni):
                return

    def ferma(self) -> None:
        self._fermo.set()
        if self._filo is not None:
            self._filo.join(5.0)
        try:
            file_del_battito().unlink(missing_ok=True)
        except OSError:
            return


__all__ = ["Battito", "misura", "resoconto"]
