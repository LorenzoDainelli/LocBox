from __future__ import annotations

import numpy
import pytest

from officina.ritocco import maschere
from officina.web import la_tua_mano as mano
from officina.web.prova_sul_video import esito


def _disco(raggio: float, x: float = 160, y: float = 120, lati=(320, 240)) -> bytes:
    larga, alta = lati
    righe, colonne = numpy.ogrid[:alta, :larga]
    piena = (righe - y) ** 2 + (colonne - x) ** 2 <= raggio ** 2
    return maschere.comprimi(piena, (0, 0), larga, alta)


def _area(dati: bytes) -> int:
    return int(maschere.apri(dati).maschera.sum())


NOTE = [0, 100, 200, 300]


def _vicina(f: int) -> int:
    return min(NOTE, key=lambda t: (abs(t - f), t))


def test_le_spinte_vanno_dalla_piu_stretta_alla_piu_larga():
    dati = _disco(60)
    tutte = mano.spinte(dati)
    aree = [_area(tutte[s]) for s in mano.SPINTE]
    assert aree == sorted(aree) and len(set(aree)) == len(aree)
    assert tutte[mano.FERMA] == dati
    lato = _area(dati) ** 0.5
    attesa = numpy.pi * (60 - 0.03 * lato) ** 2
    assert _area(tutte[-0.03]) == pytest.approx(attesa, rel=0.03)


def test_al_bordo_del_quadro_non_si_stringe_dal_lato_tagliato_fuori():
    dati = _disco(60, x=0)
    stretta = maschere.intera(maschere.apri(mano.spinte(dati)[-0.05]))
    assert stretta[120, 0] and not stretta[120, 59]


def test_vuota_o_niente_resta_com_e():
    assert set(mano.spinte(None).values()) == {None}


def test_impara_la_mano_stretta_e_lascia_stare_quella_di_sam():
    fotogrammi = [f for f in range(301) if f not in NOTE]
    tue = {f for f in range(301) if _vicina(f) in (0, 100)}
    trovate = {f: _disco(60) for f in fotogrammi}
    risposte = {f: _disco(56 if f in tue else 60) for f in fotogrammi}
    dati = mano.misura(risposte, trovate, tue, _vicina, NOTE, esito)

    def media(modo, quali):
        return numpy.mean([dati["esiti"][modo][f]["iou"] for f in quali])

    di_sam = [f for f in fotogrammi if f not in tue]
    prima = numpy.mean([esito(risposte[f], trovate[f])["iou"] for f in sorted(tue)[1:50]])
    for modo in (mano.CHI_E_VICINO, mano.CHI_L_HA_FATTA):
        assert media(modo, sorted(tue - set(NOTE))) > prima + 0.05
        assert media(modo, di_sam) == pytest.approx(1.0, abs=0.001)
    spinte = {(m, chi): s for m, chi, s in dati["misure"]}
    assert spinte[0, "tua"] == spinte[1, "tua"] < 0 == spinte[0, "sam"]


def test_la_misura_viene_sempre_dall_altra_meta():
    voti = {f: {s: float(s == (-0.05 if _vicina(f) in (0, 200) else 0.03))
                for s in mano.SPINTE} for f in range(301) if f not in NOTE}
    scelte, _ = mano.impara(voti, set(), _vicina, NOTE)
    assert scelte[mano.UNA_SOLA][10] == 0.03 and scelte[mano.UNA_SOLA][110] == -0.05


def test_con_poche_risposte_non_si_impara_niente():
    voti = {f: {s: float(s == -0.05) for s in mano.SPINTE} for f in range(1, 12)}
    assert mano.migliore(voti, list(voti)) == mano.FERMA


def test_le_righe_dicono_solo_numeri():
    righe = mano.righe({"misure": [[0, "tua", -0.03]], "modi": {
        mano.UNA_SOLA: {"tutti": {"iou": 0.9}}}}, lambda c: f"iou {c['iou']}")
    assert "metà 1 tua -0.03" in righe[0]
    assert righe[1].strip() == "una misura per tutte, tutti: iou 0.9"
    assert mano.righe(None, str) == []
