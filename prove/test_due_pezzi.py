from __future__ import annotations

import numpy
import pytest

from officina.ritocco import due_pezzi, maschere, segui
from officina.web import causa_dell_errore as causa
from prove.test_causa_dell_errore import _corri, ogni_venti  # noqa: F401
from prove.test_prova_sul_video import _bravi, _giusta, _prova, pronto  # noqa: F401


def _braccio(alta=120, larga=160):
    mano = numpy.zeros((alta, larga), dtype=bool)
    mano[70:110, 60:90] = True
    intero = mano.copy()
    intero[10:70, 65:85] = True
    return mano, intero


def test_i_punti_stanno_dentro_la_sagoma_e_lontani_fra_loro():
    mano, _ = _braccio()
    punti = due_pezzi.punti_dentro(mano)
    assert len(punti) == due_pezzi.PUNTI == len(set(punti))
    assert all(mano[int(y * 120), int(x * 160)] for x, y in punti)
    assert due_pezzi.punti_dentro(numpy.zeros((9, 9), dtype=bool)) == []
    uno = numpy.zeros((900, 900), dtype=bool)
    uno[5, 7] = True
    assert len(due_pezzi.punti_dentro(uno)) == 1


def test_l_intero_contiene_la_sagoma_ed_e_piu_grande_ma_non_tutto():
    mano, intero = _braccio()
    altrove = numpy.roll(intero, 60, axis=1)
    tutto = numpy.ones_like(mano)
    scelto = due_pezzi.l_intero(mano, [(mano, 0.99), (altrove, 0.98), (tutto, 0.97),
                                       (intero, 0.6)])
    assert (scelto == intero).all()
    assert due_pezzi.l_intero(mano, [(mano, 0.99), (tutto, 0.9)]) is None


def test_il_resto_e_l_avambraccio_senza_i_bordi_sottili():
    mano, intero = _braccio()
    bordo = numpy.zeros_like(mano)
    bordo[69:111, 59:91] = True
    resto = due_pezzi.il_resto(mano, intero | bordo, None)
    assert not (resto & mano).any()
    assert (resto & (intero & ~mano)).sum() > 0.95 * (intero & ~mano).sum()
    assert not resto[75:, :].any()
    assert due_pezzi.il_resto(mano, bordo) is None
    assert due_pezzi.il_resto(mano, None) is None
    assert due_pezzi.il_resto(mano, numpy.roll(intero, 60, axis=1)) is None


def test_il_resto_accompagna_solo_i_fotogrammi_che_hanno_la_sagoma():
    mano, intero = _braccio()
    voci = [(segui.OGGETTO, 0, mano), (segui.OGGETTO, 5, None), (segui.OGGETTO, 9, mano)]
    fuori = segui._col_resto(voci, {0: intero, 5: intero, 7: intero})
    assert [(o, f) for o, f, _ in fuori] == [(1, 0), (1, 5), (1, 9), (2, 0)]


def test_le_uscite_si_guardano_arrivando_da_un_altra_sagoma():
    tratti = causa.per_le_uscite({0: b"a", 20: b"b", 30: b"", 40: b"c"})
    assert [(t.da, t.inizio, t.fine) for t in tratti] == [(20, 0, 0), (0, 20, 20), (20, 40, 40)]
    assert causa.per_le_uscite({0: b"a"}) == []


def _allarga(dati: bytes) -> bytes:
    pezzo = maschere.apri(dati)
    piena = maschere.intera(pezzo)
    cima = int(numpy.flatnonzero(piena.any(axis=1))[0])
    colonne = numpy.flatnonzero(piena.any(axis=0))
    piena[max(0, cima - 6):cima, colonne[0]:colonne[-1] + 1] = True
    if cima < 3:
        piena[:, colonne[-1] + 1:colonne[-1] + 7] = True
    return maschere.comprimi(piena, (0, 0), pezzo.larghezza, pezzo.altezza)


def test_la_prova_da_a_sam_anche_il_resto_trovato_da_sola(
        pronto, monkeypatch, ogni_venti):  # noqa: F811
    monkeypatch.setattr(causa, "I_DUE_PEZZI",
                        (causa.DUE_FOTO, causa.DUE_USCITA, causa.DUE_LARGO, causa.DUE_TUTTO))
    prova, al_clic = _prova(pronto, _bravi(), monkeypatch, causa=True)
    guardate = []

    def intera(cartella, chiave, percorso, sagoma, fotogramma=None, sfondo=None):
        guardate.append(fotogramma)
        return {"maschera": _allarga(sagoma)}

    al_clic.intera = intera
    fatto = _corri(prova, pronto)["causa"]
    assert guardate == [0, 20, 40]
    con = [c["opzioni"][due_pezzi.DUE_PEZZI] for c in al_clic.chiamate
           if due_pezzi.DUE_PEZZI in (c["opzioni"] or {})]
    assert con and all(set(resti) <= {0, 20, 40} for resti in con)
    for resti in con:
        for f, dati in resti.items():
            sua = maschere.intera(maschere.apri(_giusta(f)))
            assert not (maschere.intera(maschere.apri(dati)) & sua).any()
    assert set(fatto["due_pezzi"]) == {fatto["modo"], *causa.I_DUE_PEZZI}
    testo = "\n".join(causa.dettagli(fatto))
    assert "due_foto, resto trovato" in testo
    assert "due_largo, resto trovato" in testo and "due_foto, grosso_dove_serve" in testo
    assert fatto["taglio"]["migliore"] in fatto["taglio"]["modi"]
    for dati in fatto["taglio"]["modi"].values():
        assert dati["conti"]["senza le tue strette"]["con"] <= dati["conti"]["tutti"]["con"]
    guardate.clear()
    al_clic.chiamate.clear()
    assert _corri(prova, pronto)["causa"] == fatto
    assert not guardate and not al_clic.chiamate


def test_la_memoria_di_sam_torna_come_era_anche_se_si_rompe(tmp_path, monkeypatch):
    class _Modello:

        non_overlap_masks_for_mem_enc = False

    seguitore = segui.Seguitore(tmp_path)
    seguitore._modello = _Modello()
    visto = []

    def cade(*_, **__):
        visto.append(seguitore._modello.non_overlap_masks_for_mem_enc)
        raise RuntimeError

    monkeypatch.setattr(seguitore, "_segui", cade)
    mano, intero = _braccio()
    with pytest.raises(RuntimeError):
        seguitore.segui(None, {0: mano}, [], None,
                        opzioni={due_pezzi.DUE_PEZZI: {0: intero & ~mano}})
    assert visto == [True] and seguitore._modello.non_overlap_masks_for_mem_enc is False


def test_la_prova_mette_insieme_i_due_tagli_e_conta_a_parte(
        pronto, monkeypatch, ogni_venti):  # noqa: F811
    prova, _ = _prova(pronto, _bravi(), monkeypatch, causa=True)
    monkeypatch.setattr(prova, "_uscite", lambda video, tenute: {
        f: _allarga(dati) for f, dati in tenute.items()})
    fatto = _corri(prova, pronto)["causa"]
    modi = fatto["taglio"]["modi"]
    assert {"i due tagli, a_meta", "i due tagli, d_accordo"} <= set(modi)
    assert "i due tagli, a_meta: con" in "\n".join(causa.dettagli(fatto))
