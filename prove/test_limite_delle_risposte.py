from __future__ import annotations

import numpy
import pytest

from officina.web import causa_dell_errore as causa
from officina.web import due_sensi, limite_delle_risposte
from prove.test_causa_dell_errore import (  # noqa: F401
    _bravi,
    _corri,
    _prova,
    ogni_venti,
    pronto,
)
from prove.test_due_pezzi import _allarga
from prove.test_due_sensi import _chiusa, _scatola


def test_una_sagoma_che_si_sposta_e_basta_non_si_contraddice():
    risposte = {0: _chiusa(_scatola(30, 70)), 1: _chiusa(_scatola(36, 76, 47, 87))}
    assert limite_delle_risposte.fra_vicine(risposte, set()) == {
        "sam e poi sam": {"coppie": 1, "iou": 1.0, "troppo": 0.0, "manca": 0.0}}


def test_due_mani_diverse_si_vedono_e_restano_divise():
    larga, stretta = _chiusa(_scatola(20, 70)), _chiusa(_scatola(20, 60))
    risposte = {0: larga, 1: larga, 2: stretta, 3: stretta, 9: larga, 10: b""}
    conti = limite_delle_risposte.fra_vicine(risposte, {2, 3})
    assert {chi: conto["coppie"] for chi, conto in conti.items()} == {
        "sam e poi sam": 1, "sam e poi tua": 1, "tua e poi tua": 1}
    assert conti["sam e poi sam"]["iou"] == conti["tua e poi tua"]["iou"] == 1.0
    assert conti["sam e poi tua"]["manca"] == pytest.approx(0.2, abs=0.01)
    assert conti["sam e poi tua"]["troppo"] == 0.0


def test_niente_coppie_o_sagome_vuote_non_rompe():
    vuota = _chiusa(numpy.zeros((120, 160), bool))
    assert limite_delle_risposte.fra_vicine({}, set()) == {}
    assert limite_delle_risposte.fra_vicine({0: vuota, 1: vuota, 5: b"x"}, set()) == {}
    assert limite_delle_risposte.righe(None, None, str) == []


def test_le_quadruple_provano_anche_il_taglio_e_la_seconda_volta_si_ritrovano(
        pronto, monkeypatch, ogni_venti):  # noqa: F811
    prova, al_clic = _prova(pronto, _bravi(), monkeypatch, causa=True)
    monkeypatch.setattr(prova, "_uscite", lambda video, tenute: {
        f: _allarga(dati) for f, dati in tenute.items()})
    vero, giri = prova._passaggio, {}

    def passaggio(video, nome, tenute, tratti, opz):
        fuori = vero(video, nome, tenute, tratti, opz)
        giri[nome] = set(tenute), opz
        if nome == causa.QUATTRO_USCITE:
            return {f: _allarga(dati) for f, dati in tenute.items()}
        return fuori

    monkeypatch.setattr(prova, "_passaggio", passaggio)
    monkeypatch.setattr(limite_delle_risposte, "ACCANTO", 4)
    fatto = _corri(prova, pronto)["causa"]
    assert set(causa.CON_LE_QUADRUPLE) <= set(giri) and set(giri) <= set(causa.TUTTI)
    dati = fatto[limite_delle_risposte.QUADRUPLE_TAGLIO]
    tenute = giri[causa.QUATTRO_SENZA][0]
    assert dati["tenute"] == len(tenute) == fatto["prove"][causa.QUADRUPLE]["tenute"]
    assert set(dati["modi"]) == {due_sensi.SENZA, due_sensi.CON}
    con = dati["modi"][due_sensi.CON]["tutti"]["con"]
    assert con == dati["modi"][due_sensi.SENZA]["tutti"]["con"]
    assert con == fatto["due_pezzi"][fatto["modo"]]["conti"]["tutti"]["con"] - len(
        fatto["prove"][causa.QUADRUPLE]["in_piu"])
    assert fatto["limite"]
    testo = "\n".join(causa.dettagli(fatto))
    assert "quadruple con il taglio: sagome" in testo and "risposte vicine a confronto" in testo
    al_clic.chiamate.clear()
    assert _corri(prova, pronto)["causa"] == fatto and not al_clic.chiamate


def test_senza_un_pezzo_da_tagliare_le_quadruple_non_costano_altro(
        pronto, monkeypatch, ogni_venti):  # noqa: F811
    prova, _ = _prova(pronto, _bravi(), monkeypatch, causa=True)
    monkeypatch.setattr(prova, "_uscite", lambda video, tenute: dict(tenute))
    vero, giri = prova._passaggio, []
    monkeypatch.setattr(prova, "_passaggio", lambda video, nome, *altro: (
        giri.append(nome), vero(video, nome, *altro))[1])
    fatto = _corri(prova, pronto)["causa"]
    assert limite_delle_risposte.QUADRUPLE_TAGLIO not in fatto
    assert not set(giri) & set(causa.CON_LE_QUADRUPLE)
