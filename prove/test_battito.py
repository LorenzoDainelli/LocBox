from __future__ import annotations

import json
import sys
import time
from types import SimpleNamespace

import pytest

from officina.programma import battito


@pytest.fixture(autouse=True)
def casa(tmp_path, monkeypatch):
    monkeypatch.setenv("OFFICINA_CASA_PROGRAMMA", str(tmp_path))


def _aspetta(cosa) -> None:
    scade = time.monotonic() + 10
    while not cosa():
        assert time.monotonic() < scade
        time.sleep(0.02)


def _misura():
    return {"quando": "2026-12-27 23:00:00", "libera": 0.3, "totale": 31.5, "processore": 97,
            "programma": 24.2, "processi": 9}


def test_chi_chiude_bene_non_lascia_niente():
    polso = battito.Battito(ogni=0.02, prendi=_misura)
    polso.parti()
    _aspetta(battito.file_del_battito().exists)
    polso.ferma()
    assert not battito.file_del_battito().exists()
    battito.Battito(ogni=60, prendi=_misura).parti()
    assert battito.resoconto() == "Chiusure improvvise: nessuna, da quando si misura."


def test_dopo_uno_spegnimento_restano_le_ultime_misure():
    battito.file_del_battito().write_text(json.dumps([_misura()]), encoding="utf-8")
    polso = battito.Battito(ogni=60, prendi=_misura)
    polso.parti()
    polso.ferma()
    testo = battito.resoconto()
    assert "RAM libera 0.3 di 31.5 GB" in testo and "processore 97%" in testo
    assert "LocBox 24.2 GB in 9 processi" in testo


def test_si_tengono_poche_misure_e_poche_storie():
    polso = battito.Battito(ogni=0.001, prendi=_misura)
    polso.parti()
    _aspetta(lambda: len(battito._leggi(battito.file_del_battito(), list)) == battito.QUANTI)
    time.sleep(0.05)
    assert len(battito._leggi(battito.file_del_battito(), list)) == battito.QUANTI
    polso.ferma()
    for _ in range(battito.STORIE + 3):
        battito.file_del_battito().write_text(json.dumps([_misura()]), encoding="utf-8")
        polso = battito.Battito(ogni=60, prendi=_misura)
        polso.parti()
        polso.ferma()
    assert len(battito._leggi(battito.file_delle_chiusure(), list)) == battito.STORIE


def test_un_file_rotto_a_meta_non_ferma_l_avvio():
    battito.file_del_battito().write_bytes(b"\x00\x00\x00[{")
    polso = battito.Battito(ogni=60, prendi=_misura)
    polso.parti()
    polso.ferma()
    assert "nessuna" in battito.resoconto()


def test_la_misura_ha_solo_numeri(monkeypatch):
    peso = SimpleNamespace(memory_info=lambda: SimpleNamespace(rss=2 * battito.GIGA))
    peso.children = lambda recursive: [peso]
    monkeypatch.setitem(sys.modules, "psutil", SimpleNamespace(
        Error=RuntimeError, Process=lambda: peso, cpu_percent=lambda: 41.7,
        virtual_memory=lambda: SimpleNamespace(available=3 * battito.GIGA, total=32 * battito.GIGA)))
    presa = battito.misura()
    assert set(presa) == {"quando", "libera", "totale", "processore", "programma", "processi"}
    assert all(isinstance(v, (int, float)) for k, v in presa.items() if k != "quando")
