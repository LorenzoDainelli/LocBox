from __future__ import annotations

import json
import math
import time
from pathlib import Path

import pytest

FILE_DELLE_DURATE = Path(__file__).with_name("durate.json")
SI_SCRIVE_DA = 0.2
PESO_DI_UNA_PREPARAZIONE = 2


def chiave(nodeid: str) -> str:
    file, separa, resto = nodeid.partition("::")
    return f"{file.rsplit('/', 1)[-1]}{separa}{resto}"


def _secondi(valore) -> float:
    if isinstance(valore, bool) or not isinstance(valore, (int, float)):
        raise TypeError("non è un tempo")
    if not math.isfinite(valore) or valore < 0:
        raise ValueError("non è un tempo")
    return float(valore)


def leggi(percorso: Path | None = None) -> dict | None:
    try:
        dati = json.loads(Path(percorso or FILE_DELLE_DURATE).read_text(encoding="utf-8"))
        letto = {"tipico": _secondi(dati["tipico"]),
                 "preparazioni": {k: _secondi(v) for k, v in dati["preparazioni"].items()},
                 "prove": {k: _secondi(v) for k, v in dati["prove"].items()}}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError,
            RecursionError):
        return None
    return letto if letto["tipico"] > 0 else None


def dividi(prove: list[tuple[str, tuple]], quanti: int, durate: dict | None) -> list[int]:
    if durate is None:
        return [indice % quanti + 1 for indice in range(len(prove))]
    note = durate["preparazioni"]
    nomi = [chiave(nodeid) for nodeid, _ in prove]
    costi = [durate["prove"].get(nome, durate["tipico"]) for nome in nomi]
    servono = []
    for nome, (_, fixture) in zip(nomi, prove):
        file = nome.partition("::")[0]
        servono.append(tuple(k for f in fixture for k in (f, f"{file}::{f}") if k in note))
    carichi = [0.0] * quanti
    pronte: list[set] = [set() for _ in range(quanti)]
    scelte = [0] * len(prove)
    for indice in sorted(range(len(prove)), key=lambda i: (-costi[i], i)):
        nuove = [sum(note[k] for k in servono[indice] if k not in gia) for gia in pronte]
        voti = [carico + PESO_DI_UNA_PREPARAZIONE * nuova for carico, nuova in zip(carichi, nuove)]
        scelto = voti.index(min(voti))
        carichi[scelto] += costi[indice] + nuove[scelto]
        pronte[scelto].update(servono[indice])
        scelte[indice] = scelto + 1
    return scelte


class Cronometro:
    def __init__(self, pezzo: str = "") -> None:
        self.pezzo = pezzo
        self.prove: dict[str, float] = {}
        self.preparazioni: dict[str, float] = {}
        self.in_corso = ""

    def fase(self, nodeid: str, secondi: float) -> None:
        nome = chiave(nodeid)
        self.prove[nome] = self.prove.get(nome, 0.0) + secondi

    def pytest_runtest_logstart(self, nodeid):
        self.in_corso = nodeid

    def pytest_runtest_logreport(self, report):
        self.fase(report.nodeid, report.duration)

    @pytest.hookimpl(hookwrapper=True)
    def pytest_fixture_setup(self, fixturedef, request):
        partenza = time.perf_counter()
        yield
        secondi = time.perf_counter() - partenza
        if fixturedef.scope == "function":
            return
        nome = fixturedef.argname
        if fixturedef.scope != "session":
            nome = f"{chiave(request.node.nodeid)}::{nome}"
        self.preparazioni[nome] = self.preparazioni.get(nome, 0.0) + secondi
        if self.in_corso:
            self.fase(self.in_corso, -secondi)

    def pytest_terminal_summary(self, terminalreporter):
        for riga in self.righe():
            terminalreporter.write_line(riga)

    def righe(self) -> list[str]:
        totale = sum(max(0.0, secondi) for secondi in self.prove.values())
        righe = [f"@totale {self.pezzo} {len(self.prove)} {totale:.2f}"]
        righe += [f"@preparazione {secondi:.2f} {nome}"
                  for nome, secondi in sorted(self.preparazioni.items())
                  if secondi >= SI_SCRIVE_DA]
        righe += [f"@durata {secondi:.2f} {nome}"
                  for nome, secondi in sorted(self.prove.items())
                  if secondi >= SI_SCRIVE_DA]
        return righe
