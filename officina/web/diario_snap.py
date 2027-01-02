from __future__ import annotations

import threading
import time
from collections import Counter
from contextlib import contextmanager

from officina import registro

STATO = "snap_diario"
QUANTI_GUASTI = 60
QUANTI_PASSI = 30
NOMI = ("nello zip adesso",
        "foto",
        "video",
        "con la scritta",
        "scritta tolta da te",
        "scritta in dubbio",
        "non si leggono",
        "uniti da te a un altro",
        "già in LocBox, di sicuro",
        "già in LocBox, forse",
        "già in LocBox, hai detto di no",
        "tenuti",
        "scartati",
        "da scegliere",
        "salvati in LocBox",
        "salvati senza nome",
        "non più negli zip")

QUANTI = (
    "SELECT coalesce(sum(qui = 1), 0), "
    "coalesce(sum(qui = 1 AND video = 0), 0), "
    "coalesce(sum(qui = 1 AND video = 1), 0), "
    "coalesce(sum(qui = 1 AND strati <> '{}'), 0), "
    "coalesce(sum(qui = 1 AND strati <> '{}' AND scritta = 0), 0), "
    "coalesce(sum(qui = 1 AND scritta_dubbia = 1), 0), "
    "coalesce(sum(qui = 1 AND rovinato = 1), 0), "
    "coalesce(sum(qui = 1 AND unito_a IS NOT NULL), 0), "
    "coalesce(sum(qui = 1 AND gia = 'sicuro'), 0), "
    "coalesce(sum(qui = 1 AND gia = 'forse'), 0), "
    "coalesce(sum(qui = 1 AND gia = 'no'), 0), "
    "coalesce(sum(qui = 1 AND scelta = 'si'), 0), "
    "coalesce(sum(qui = 1 AND scelta = 'no'), 0), "
    "coalesce(sum(qui = 1 AND scelta IS NULL AND importato_il IS NULL), 0), "
    "coalesce(sum(importato_il IS NOT NULL), 0), "
    "coalesce(sum(importato_il IS NOT NULL AND nome IS NULL AND unito_a IS NULL), 0), "
    "coalesce(sum(qui = 0), 0) FROM snap")

_serratura = threading.Lock()


def _letto(archivio) -> dict:
    return archivio.stato(STATO) or {}


def _cambia(archivio, fai) -> None:
    with _serratura:
        tenuto = _letto(archivio)
        fai(tenuto)
        archivio.salva_stato(STATO, tenuto)


def segna(archivio, passo: str, numeri: dict) -> None:
    def fai(tenuto: dict) -> None:
        passi = [p for p in tenuto.get("passi", []) if p[0] != passo]
        tenuto["passi"] = [*passi, [passo, numeri]][-QUANTI_PASSI:]

    _cambia(archivio, fai)


def _che_guasto(passo: str, errore: BaseException) -> str:
    dove = registro.dove_si_e_rotto(errore)
    codice = getattr(errore, "codice", "")
    return " · ".join([passo, str(dove["guasto"]), *([str(codice)] if codice else []),
                       *([f"{dove['dove']} riga {dove['riga']}"] if "dove" in dove else [])])


def guasto(archivio, passo: str, errore: BaseException | str) -> None:
    detto = f"{passo} · {errore}" if isinstance(errore, str) else _che_guasto(passo, errore)

    def fai(tenuto: dict) -> None:
        guasti = tenuto.setdefault("guasti", {})
        if detto in guasti or len(guasti) < QUANTI_GUASTI:
            guasti[detto] = guasti.get(detto, 0) + 1
        else:
            tenuto["altri"] = tenuto.get("altri", 0) + 1

    _cambia(archivio, fai)


def dimentica(archivio, passo: str) -> None:
    def fai(tenuto: dict) -> None:
        tenuto["guasti"] = {k: v for k, v in tenuto.get("guasti", {}).items()
                            if not k.startswith(f"{passo} · ")}

    _cambia(archivio, fai)


def azzera(archivio) -> None:
    archivio.salva_stato(STATO, {})


@contextmanager
def lavoro(archivio, passo: str, fermato=lambda: False):
    partito = time.monotonic()
    segna(archivio, passo, {"esito": "non finito"})
    try:
        yield
    except Exception as errore:
        guasto(archivio, passo, errore)
        segna(archivio, passo, {"esito": "rotto", "secondi": round(time.monotonic() - partito, 1),
                                "giro": registro.passi_del_guasto(errore)})
        raise
    segna(archivio, passo, {"esito": "fermato" if fermato() else "finito", "secondi": round(time.monotonic() - partito, 1)})


def _unioni(connessione) -> list[str]:
    import json

    lunghi = Counter(len(json.loads(r[0])) for r in connessione.execute(
        "SELECT pezzi FROM snap WHERE qui = 1 AND video = 1"))
    risposte = Counter(r[0] or "senza risposta" for r in connessione.execute(
        "SELECT risposta FROM snap_coppie"))
    in_galleria = connessione.execute(
        "SELECT count(*) FROM snap s WHERE s.nome IS NOT NULL AND s.importato_il IS NOT NULL "
        "AND EXISTS (SELECT 1 FROM percorsi p WHERE p.nome = s.nome)").fetchone()[0]
    return [f"salvati e arrivati in Galleria: {in_galleria}",
            "video per numero di pezzi: " + (" · ".join(
                f"{pezzi}: {quanti}" for pezzi, quanti in sorted(lunghi.items())) or "nessuno"),
            "«è un video solo?»: " + (" · ".join(
                f"{detto}: {quanti}" for detto, quanti in sorted(risposte.items())) or "nessuno")]


def dettagli(archivio, adesso: list[str]) -> str:
    tenuto = _letto(archivio)
    with archivio.lettura() as connessione:
        conti = [f"{nome}: {quanti}" for nome, quanti in
                 zip(NOMI, connessione.execute(QUANTI).fetchone(), strict=True)]
        unioni = _unioni(connessione)
    righe = ["snap di Snapchat", *adesso, *conti, *unioni, "", "ultimi passi:"]
    for passo, numeri in tenuto.get("passi", []):
        giro = numeri.get("giro", "")
        righe.append(f"  {passo}: " + " · ".join(
            f"{k} {v}" for k, v in numeri.items() if k != "giro"))
        righe += [f"    {riga}" for riga in giro.splitlines()]
    guasti = tenuto.get("guasti", {})
    righe += ["", f"guasti: {sum(guasti.values()) + tenuto.get('altri', 0)}",
              *(f"  {quante} volte · {detto}" for detto, quante in
                sorted(guasti.items(), key=lambda g: -g[1]))]
    return "\n".join(righe)
