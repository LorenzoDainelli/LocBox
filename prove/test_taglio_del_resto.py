from __future__ import annotations

import numpy

from officina.ritocco import maschere
from officina.web import taglio_del_resto as taglio
from prove.test_due_pezzi import _braccio


def _chiusa(piena):
    return maschere.comprimi(piena, (0, 0), piena.shape[1], piena.shape[0])


def _aperta(dati):
    return maschere.intera(maschere.apri(dati))


def test_il_taglio_toglie_l_avambraccio_e_lascia_il_bordo():
    mano, intero = _braccio()
    rosicata = mano.copy()
    rosicata[:, 60] = rosicata[109] = False
    fuori = _aperta(taglio.taglia(_chiusa(intero), _chiusa(rosicata)))
    assert (fuori & mano).sum() == mano.sum()
    assert (fuori & ~mano).sum() < 0.02 * (intero & ~mano).sum()


def test_senza_un_pezzo_grosso_la_sagoma_resta_identica():
    mano, _ = _braccio()
    rosicata = mano.copy()
    rosicata[:, 60] = False
    base = _chiusa(mano)
    assert taglio.taglia(base, _chiusa(rosicata)) is base
    assert taglio.taglia(base, None) is base
    assert taglio.taglia(base, _chiusa(numpy.zeros_like(mano))) is base
    assert taglio.taglia(None, base) is None


def test_il_resto_staccato_non_tocca_il_bordo_e_sparisce_se_e_piccolo():
    mano, intero = _braccio()
    resto = intero & ~mano
    lontano = taglio.stacca(resto, mano)
    assert lontano[:65].any() and not lontano[68:].any() and not (lontano & ~resto).any()
    vicino = numpy.zeros_like(mano)
    vicino[68:70, 60:90] = True
    assert taglio.stacca(vicino, mano) is None and taglio.stacca(None, mano) is None


def test_si_taglia_solo_vicino_alle_sagome_dove_il_resto_conta():
    mano, intero = _braccio()
    base, due = {1: _chiusa(intero), 9: _chiusa(intero)}, {1: _chiusa(mano), 9: _chiusa(mano)}
    serve = taglio.dove_serve([[0, 0.5], [10, 0.07]])
    assert serve == {0}
    for modo in (taglio.DOVE_SERVE, taglio.TUTTI_E_DUE):
        fuori = taglio.unisci(modo, base, due, [1, 9], lambda f: 0 if f < 5 else 10, serve)
        assert fuori[9] == base[9]
        assert (_aperta(fuori[1]) & ~mano).sum() < 0.02 * (intero & ~mano).sum()
    ovunque = taglio.unisci(taglio.GROSSO, base, due, [1, 9], lambda _: 10, serve)
    assert all(_aperta(dati)[:60].sum() < 20 for dati in ovunque.values())


def test_il_confine_di_mezzo_sta_a_meta_fra_i_due_tagli():
    corta, lunga = numpy.zeros((60, 40), bool), numpy.zeros((60, 40), bool)
    corta[30:50, 10:30] = lunga[10:50, 10:30] = True
    mezzo = taglio.confine_di_mezzo(corta, lunga)
    assert (mezzo & corta).sum() == corta.sum() and not (mezzo & ~lunga).any()
    assert 19 <= int(numpy.flatnonzero(mezzo[:, 20])[0]) <= 21
    assert (taglio.confine_di_mezzo(lunga, corta) == mezzo).all()
    assert (taglio.confine_di_mezzo(corta, corta) == corta).all()


def test_i_due_tagli_insieme_tolgono_solo_dove_sono_d_accordo():
    mano, intero = _braccio()
    una, altra = _chiusa(mano), _chiusa(intero)
    assert (_aperta(taglio.metti_insieme(taglio.D_ACCORDO, una, altra)) == intero).all()
    a_meta = _aperta(taglio.metti_insieme(taglio.A_META, una, altra))
    assert mano.sum() < a_meta.sum() < intero.sum()
    assert taglio.metti_insieme(taglio.A_META, una, una) is una
    assert taglio.metti_insieme(taglio.A_META, None, altra) is altra
    assert taglio.metti_insieme(taglio.D_ACCORDO, una, None) is una
    assert taglio.metti_insieme(taglio.D_ACCORDO, None, None) is None
