from __future__ import annotations

import numpy
import pytest

from officina.ritocco import maschere, visti
from officina.web import causa_dell_errore as causa
from officina.web import due_sensi, prova_sul_video
from officina.web.prova_sul_video import esito
from prove.test_causa_dell_errore import (  # noqa: F401
    _bravi,
    _corri,
    _prova,
    ogni_venti,
    pronto,
)
from prove.test_due_pezzi import _allarga


def _chiusa(piena):
    return maschere.comprimi(piena, (0, 0), piena.shape[1], piena.shape[0])


def _aperta(dati):
    return maschere.intera(maschere.apri(dati))


def _scatola(alto, basso, sinistra=40, destra=80):
    piena = numpy.zeros((120, 160), dtype=bool)
    piena[alto:basso, sinistra:destra] = True
    return piena


def test_la_controprova_arriva_sulla_sagoma_dopo_nei_due_sensi():
    avanti, indietro = due_sensi.controprove({0: b"a", 20: b"b", 30: b"", 40: b"c"})
    assert [(t.da, t.inizio, t.fine) for t in avanti] == [(0, 20, 20), (20, 40, 40)]
    assert [(t.da, t.inizio, t.fine) for t in indietro] == [(20, 0, 0), (40, 20, 20)]


def test_i_due_sensi_coprono_tutto_e_non_passano_sopra_le_sagome():
    letti = [f for f in range(50) if f not in (10, 30)]
    avanti, indietro = due_sensi.tratti({10: b"a", 30: b"b"}, letti)
    assert [(t.da, t.inizio, t.fine) for t in avanti] == [(10, 11, 29), (30, 31, 49)]
    assert [(t.da, t.inizio, t.fine) for t in indietro] == [(10, 0, 9), (30, 11, 29)]


@pytest.mark.parametrize("modo", due_sensi.MODI)
def test_i_pesi_fanno_uno_e_vicino_a_una_sagoma_vince_lei(modo):
    for f in range(1, 100):
        uno, altro = due_sensi.pesi(modo, f, 0, 100, (0.8, 0.8))
        assert uno + altro == pytest.approx(1.0) and min(uno, altro) >= 0
        assert f == 50 or (uno > altro) == (f < 50)


def test_chi_sbaglia_la_controprova_conta_solo_vicino_alla_sua_sagoma():
    fiducia = (0.5, 0.98)
    assert due_sensi.pesi(due_sensi.SCELTA, 40, 0, 100, fiducia) == (0.0, 1.0)
    assert due_sensi.pesi(due_sensi.SCELTA, 2, 0, 100, fiducia) == (1.0, 0.0)
    assert due_sensi.pesi(due_sensi.PROVA, 40, 0, 100, fiducia)[1] > 0.85
    assert due_sensi.pesi(due_sensi.VICINO, 40, 0, 100, fiducia) == (1.0, 0.0)


def test_il_pezzo_staccato_torna_se_lo_vede_il_senso_piu_affidabile():
    intera = _scatola(20, 60) | _scatola(80, 110, 100, 130)
    monca = _scatola(20, 60)
    fusa = _aperta(due_sensi.fondi(_chiusa(monca), _chiusa(intera), (0.2, 0.8)))
    assert (fusa == intera).all()
    quasi_pari = _aperta(due_sensi.fondi(_chiusa(monca), _chiusa(intera), (0.45, 0.55)))
    assert (quasi_pari == intera).all()
    senza = _aperta(due_sensi.fondi(_chiusa(monca), _chiusa(intera), (0.8, 0.2)))
    assert (senza == monca).all()


def test_il_bordo_che_scivola_poco_finisce_in_mezzo():
    corta, lunga = _scatola(30, 90), _scatola(26, 90)
    fusa = _aperta(due_sensi.fondi(_chiusa(corta), _chiusa(lunga), (0.5, 0.5)))
    assert 27 <= int(numpy.flatnonzero(fusa[:, 60])[0]) <= 29
    assert not (corta & ~fusa).any() and not (fusa & ~lunga).any()


def test_un_pezzo_lungo_attaccato_si_taglia_dove_dicono_i_pesi():
    corta, lunga = _scatola(60, 100), _scatola(10, 100)
    for quanto, taglio in ((0.2, 50), (0.5, 35), (0.8, 20)):
        fusa = _aperta(due_sensi.fondi(_chiusa(corta), _chiusa(lunga), (1 - quanto, quanto)))
        for colonna in (41, 60, 78):
            assert abs(int(numpy.flatnonzero(fusa[:, colonna])[0]) - taglio) <= 2
        assert not (corta & ~fusa).any() and not (fusa & ~lunga).any()


def test_senza_niente_da_un_lato_decide_il_peso():
    piena, vuota = _chiusa(_scatola(20, 60)), _chiusa(numpy.zeros((120, 160), bool))
    assert due_sensi.fondi(piena, None, (1.0, 0.0)) is piena
    assert due_sensi.fondi(None, piena, (0.0, 1.0)) is piena
    assert (_aperta(due_sensi.fondi(piena, vuota, (0.7, 0.3))) == _scatola(20, 60)).all()
    assert due_sensi.fondi(piena, None, (0.3, 0.7)) is None
    assert due_sensi.fondi(vuota, None, (0.5, 0.5)) is None


def test_la_controprova_guarda_solo_le_sagome_tenute():
    buona, larga = _chiusa(_scatola(30, 60)), _chiusa(_scatola(0, 60))
    fiducia = due_sensi.quanto_ci_si_fida({0: buona, 20: buona}, {20: larga}, {0: buona}, esito)
    assert fiducia == {(0, 20): (pytest.approx(0.5), pytest.approx(1.0))}
    assert due_sensi.quanto_ci_si_fida({0: buona, 20: buona}, {}, {}, esito) == {
        (0, 20): (0.0, 0.0)}


def test_un_errore_che_cresce_da_un_lato_solo_si_riduce():
    vera = _scatola(40, 90)
    letti = list(range(1, 100))
    avanti = {f: _chiusa(_scatola(40 - f * 30 // 100, 90)) for f in letti}
    indietro = {f: _chiusa(vera) for f in letti}
    fiducia = {(0, 100): (esito(_chiusa(vera), _chiusa(_scatola(10, 90)))["iou"], 1.0)}
    medie = {}
    for modo in due_sensi.MODI:
        unite = due_sensi.unisci(modo, avanti, indietro, letti, fiducia)
        medie[modo] = sum(esito(_chiusa(vera), unite[f])["troppo"] for f in letti) / len(letti)
    assert medie[due_sensi.PROVA] < 0.4 * medie[due_sensi.VICINO]
    assert medie[due_sensi.SCELTA] < 0.4 * medie[due_sensi.VICINO]


def test_la_prova_misura_i_due_sensi_e_la_seconda_volta_li_ritrova(
        pronto, monkeypatch, ogni_venti):  # noqa: F811
    prova, al_clic = _prova(pronto, _bravi(), monkeypatch, causa=True)
    monkeypatch.setattr(prova, "_uscite", lambda video, tenute: {
        f: _allarga(dati) for f, dati in tenute.items()})
    vero = prova._passaggio

    def passaggio(video, nome, tenute, tratti, opz):
        fuori = vero(video, nome, tenute, tratti, opz)
        if nome.startswith("controprova"):
            return {f: _allarga(tenute[f]) for f in {t.inizio for t in tratti}}
        return fuori

    monkeypatch.setattr(prova, "_passaggio", passaggio)
    fatto = _corri(prova, pronto)["causa"]
    dati = fatto[due_sensi.DUE_SENSI]
    assert [voce[:2] for voce in dati["fiducia"]] == [[0, 20], [20, 40]]
    assert all(0 < voto < 1 for voce in dati["fiducia"] for voto in voce[2:])
    assert set(dati["modi"]) == {f"{modo}, {come}" for modo in due_sensi.MODI
                                 for come in (due_sensi.SENZA, due_sensi.CON,
                                              due_sensi.MISURATO)}
    assert len(dati["misurati"]) == 4
    assert all(voce[5] >= voce[4] for voce in dati["misurati"])
    base = fatto["due_pezzi"][fatto["modo"]]["conti"]["tutti"]
    assert dati["modi"][f"{due_sensi.VICINO}, {due_sensi.SENZA}"]["tutti"]["con"] == base["con"]
    assert "dai due sensi, controprova" in "\n".join(causa.dettagli(fatto))
    al_clic.chiamate.clear()
    assert _corri(prova, pronto)["causa"] == fatto and not al_clic.chiamate


def test_la_quota_sposta_il_taglio_dal_corto_al_lungo():
    corta, lunga = _chiusa(_scatola(60, 100)), _chiusa(_scatola(10, 100))
    cime = [int(numpy.flatnonzero(_aperta(due_sensi.variante(
        ("due_uscita", quota), lunga, {"due_uscita": corta}))[:, 60])[0])
        for quota in due_sensi.QUOTE]
    assert cime[0] == 60 and cime == sorted(cime, reverse=True)
    for cima, atteso in zip(cime, (60, 47, 35, 22), strict=True):
        assert abs(cima - atteso) <= 2
    assert due_sensi.variante((due_sensi.INTERA, 1.0), lunga, {"due_uscita": corta}) is lunga
    assert due_sensi.variante(("due_uscita", 0.5), lunga, {"due_uscita": lunga}) is lunga


def test_ogni_tratto_prende_il_taglio_che_arriva_meglio():
    uno, due, tre = due_sensi.varianti(["due_uscita"])[:3]
    voti = {(0, 0, 20): {uno: 0.6, due: 0.9, tre: 0.8}, (0, 20, 40): {uno: 0.95, due: 0.5, tre: 0.8}}
    assert due_sensi.scegli_le_varianti(voti) == {(0, 0, 20): due, (0, 20, 40): uno}
    assert due_sensi.di_solito(voti) == tre
    assert due_sensi.scegli_le_varianti({}) == {}
    assert due_sensi.di_solito({}) == (due_sensi.INTERA, 1.0)


def test_a_pari_voto_non_si_taglia():
    voti = {(0, 0, 20): dict.fromkeys(due_sensi.varianti(["due_uscita"]), 0.9)}
    assert due_sensi.scegli_le_varianti(voti) == {(0, 0, 20): (due_sensi.INTERA, 1.0)}


def test_le_fette_seguono_i_tratti_e_si_uniscono_se_ci_stanno():
    tenute = {0: b"a", 200: b"b", 400: b"c"}
    finte = due_sensi.controprove(tenute)
    versi = due_sensi.tratti(tenute, [f for f in range(450) if f not in tenute])
    tutti = [t for verso in (*finte, *versi) for t in verso]
    fette = due_sensi.in_fette(tutti, 0)
    assert fette == [(0, 200), (200, 400), (400, 449)]
    assert due_sensi.in_fette(tutti, 260) == [(0, 200), (200, 449)]
    assert due_sensi.in_fette(tutti, 5000) == [(0, 449)]
    assert due_sensi.in_fette([], 10) == []
    for verso in (*finte, *versi):
        divisi = [t for fetta in fette for t in due_sensi.della_fetta(verso, fetta, fette)]
        assert sorted(divisi, key=repr) == sorted(verso, key=repr)


def test_a_fette_i_risultati_non_cambiano_e_ogni_pezzo_di_video_resta_insieme(
        pronto, monkeypatch, ogni_venti):  # noqa: F811
    fatti = {}
    for quanti in (0, 100_000):
        prova, _ = _prova(pronto, _bravi(), monkeypatch, causa=True)
        monkeypatch.setattr(prova_sul_video, "quanti_insieme", lambda _tenute, q=quanti: q)
        monkeypatch.setattr(prova_sul_video.esiti_tenuti, "prendi_i_dati", lambda *_: None)
        monkeypatch.setattr(prova, "_uscite", lambda video, tenute: {
            f: _allarga(dati) for f, dati in tenute.items()})
        vero, giri, punti = prova._passaggio, [], []

        def passaggio(video, nome, tenute, tratti, opz, vero=vero, giri=giri, prova=prova,
                      punti=punti):
            fuori = vero(video, nome, tenute, tratti, opz)
            if visti.VISTI in opz and not prova._fra_le_altre:
                giri.append((opz[visti.VISTI]["gruppo"], nome))
                punti.append(prova._fetta[0])
            if nome.startswith("controprova"):
                return {f: _allarga(tenute[f]) for f in {t.inizio for t in tratti}}
            return fuori

        monkeypatch.setattr(prova, "_passaggio", passaggio)
        fatti[quanti] = _corri(prova, pronto)["causa"][due_sensi.DUE_SENSI], giri
        assert prova._fetta is None and punti == sorted(punti)
    assert fatti[0][0] == fatti[100_000][0]
    gruppi = [gruppo for gruppo, _ in fatti[0][1]]
    cambi = [g for n, g in enumerate(gruppi) if not n or g != gruppi[n - 1]]
    assert len(set(gruppi)) > 1 and len(cambi) == 2 * len(set(gruppi)) - 1
    assert sorted({n for _, n in fatti[0][1]}) == sorted({n for _, n in fatti[100_000][1]})
