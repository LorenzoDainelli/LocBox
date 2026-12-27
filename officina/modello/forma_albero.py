from __future__ import annotations

import sqlite3
from collections import Counter

from officina.modello import nodi


def _forme(righe) -> list[tuple]:
    attivi = {riga["id"] for riga in righe}
    sotto: dict[int | None, list[int]] = {}
    for riga in righe:
        padre = riga["genitore_id"] if riga["genitore_id"] in attivi else None
        sotto.setdefault(padre, []).append(riga["id"])

    def forma(quale: int | None) -> tuple:
        rami = [forma(figlio) for figlio in sotto.get(quale, [])]
        return tuple(sorted(rami, key=lambda ramo: (_quanti(ramo), ramo), reverse=True))

    return list(forma(None))


def _quanti(ramo: tuple) -> int:
    return 1 + sum(_quanti(figlio) for figlio in ramo)


def _figli(quanti: int) -> str:
    if not quanti:
        return "senza figli"
    return "1 figlio" if quanti == 1 else f"{quanti} figli"


def resoconto(connessione: sqlite3.Connection) -> str:
    cime = _forme(nodi.elenco(connessione))
    righe: list[str] = []
    livelli: Counter[int] = Counter()

    def scendi(ramo: tuple, numero: str, livello: int) -> None:
        livelli[livello] += 1
        righe.append(f"{'  ' * livello}{numero} · {_figli(len(ramo))}")
        for posto, figlio in enumerate(ramo, 1):
            scendi(figlio, f"{numero}.{posto}", livello + 1)

    for posto, cima in enumerate(cime, 1):
        scendi(cima, str(posto), 0)
    return "\n".join([
        "albero dei nodi · solo la forma",
        f"nodi: {len(righe)} · livelli: {len(livelli)} · di primo livello: {len(cime)}",
        "nodi per livello: " + (" · ".join(str(livelli[n]) for n in sorted(livelli)) or "-"),
        f"archiviati, non contati: {len(nodi.elenco(connessione, 'congelato'))}",
        "fratelli in ordine di grandezza, non di nome",
        "",
        *righe])
