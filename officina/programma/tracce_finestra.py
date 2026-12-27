from __future__ import annotations

import shutil
import time
from pathlib import Path

from officina import registro

PROFILI = "EBWebView"
CON_I_NOMI = ("History", "Visited Links", "Top Sites", "Shortcuts", "Favicons",
              "Network Action Predictor", "Session Storage", "Sessions", "Web Data")
CODE = ("", "-journal", "-wal", "-shm")
TENTATIVI = 10
PAUSA = 0.3


def cartella() -> Path:
    from officina.programma import carta

    return carta.casa() / "finestra"


def _da_togliere(dove: Path) -> list[Path]:
    base = dove / PROFILI
    if not base.is_dir() or base.is_symlink():
        return []
    return [profilo / (nome + coda) for profilo in base.iterdir()
            if profilo.is_dir() and not profilo.is_symlink()
            for nome in CON_I_NOMI for coda in CODE
            if (profilo / (nome + coda)).exists()]


def _togli(pezzo: Path) -> None:
    try:
        if pezzo.is_dir() and not pezzo.is_symlink():
            shutil.rmtree(pezzo)
        else:
            pezzo.unlink()
    except FileNotFoundError:
        return


def pulisci(dove: Path | None = None, tentativi: int = 1, pausa: float = PAUSA) -> bool:
    dove = cartella() if dove is None else Path(dove)
    for volta in range(tentativi):
        if volta:
            time.sleep(pausa)
        rimasti = 0
        try:
            for pezzo in _da_togliere(dove):
                try:
                    _togli(pezzo)
                except OSError:
                    rimasti += 1
        except OSError:
            rimasti += 1
        if not rimasti:
            return True
    registro.avviso("programma.tracce_finestra_rimaste", quante=rimasti)
    return False


__all__ = ["pulisci"]
