from __future__ import annotations

from types import SimpleNamespace

import pytest

from officina.web import in_corso, lavori, prova_sul_video
from officina.web.strade import comune, intelligenza
from prove.test_tempi_delle_pagine import cliente

__all__ = ["cliente"]


class Finto(lavori.Lavoro):
    gira = True

    @property
    def sta_lavorando(self):
        return self.gira


def test_la_quota_e_sul_lavoro_intero():
    quota = in_corso.Quota()
    assert [quota.segna(4), quota.segna(4, 0.5), quota.segna(3), quota.segna(1, 0.5)] == [0, 12, 25, 87]


def test_se_si_aggiungono_file_la_quota_ne_tiene_conto():
    quota = in_corso.Quota()
    quota.segna(4)
    assert quota.segna(2) == 50
    assert quota.segna(6) == 25


@pytest.fixture
def ia(monkeypatch):
    lavoro = Finto("l'intelligenza artificiale")
    monkeypatch.setattr(comune, "lavoro_ia", lavoro)
    monkeypatch.setitem(comune.fila_ia, "scelti", ["impronte", "volti", "corpi", "scritte"])
    monkeypatch.setitem(comune.fila_ia, "adesso", "volti")
    monkeypatch.setattr(comune.lavoro_volti, "numeri", {"fatti": 50, "totale": 100})
    monkeypatch.setattr(in_corso, "accesso", SimpleNamespace(aperto=lambda: None))
    monkeypatch.setattr(intelligenza, "quanti_mancano_ia", lambda archivio: dict.fromkeys(
        ("impronte", "volti", "corpi", "scritte"), 100))
    in_corso._pesi_ia.azzera()
    yield lavoro
    in_corso._pesi_ia.azzera()


def test_un_lavoro_da_uno_scatto_non_pesa_come_uno_da_mille(ia, monkeypatch):
    monkeypatch.setattr(intelligenza, "quanti_mancano_ia",
                        lambda archivio: {"corpi": 1911, "scritte": 1})
    monkeypatch.setitem(comune.fila_ia, "scelti", ["corpi", "scritte"])
    monkeypatch.setitem(comune.fila_ia, "adesso", "corpi")
    monkeypatch.setattr(comune.lavoro_corpi, "numeri", {"fatti": 365, "totale": 1911})
    assert in_corso.intelligenza(ia)["percento"] == 18
    monkeypatch.setitem(comune.fila_ia, "adesso", "scritte")
    assert in_corso.intelligenza(ia)["percento"] == 99


def test_un_lavoro_dell_ia_finito_vale_la_sua_parte(ia, monkeypatch):
    uno = in_corso.intelligenza(ia)
    assert (uno["percento"], uno["detto"]) == (37, "Volti · 2 di 4")
    monkeypatch.setitem(comune.fila_ia, "scelti", ["impronte", "volti"])
    assert in_corso.intelligenza(ia)["percento"] == 75


def test_la_prova_sul_video_si_vede_con_la_sua_coda(monkeypatch):
    lavoro = Finto("prova_sul_video")
    lavoro.fasi(prova=1)
    lavoro.fase("prova")
    lavoro.avanzamento.passo(50, 100)
    finta = SimpleNamespace(lavoro=lavoro, _la_coda=lambda: {"numero": 2, "totale": 4})
    monkeypatch.setattr(prova_sul_video, "_prova", finta)
    uno = in_corso.prova()
    assert (uno["nome"], uno["percento"], uno["detto"]) == ("Prova sul video", 37, "2 di 4")
    assert uno["dove"] == "/prova-sul-video"
    lavoro.gira = False
    assert in_corso.prova() is None


def test_prima_chi_usa_la_scheda_ultimo_chi_aspetta():
    ordine = in_corso.in_ordine([{"nome": "fila", "aspetta": True}, {"nome": "altro"},
                                 {"nome": "scheda", "scheda": True}])
    assert [uno["nome"] for uno in ordine] == ["scheda", "altro", "fila"]


def test_la_strada_mette_l_ia_una_volta_sola(ia, cliente, monkeypatch):
    volti = Finto("i volti")
    volti.numeri = {"fatti": 50, "totale": 100}
    monkeypatch.setattr(comune, "lavoro_volti", volti)
    elenco = cliente.get("/api/in-corso").json()["lavori"]
    assert [(uno["nome"], uno["percento"]) for uno in elenco] == [("Intelligenza artificiale", 37)]
