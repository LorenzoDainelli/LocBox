from __future__ import annotations

import cv2
import numpy
import pytest

from officina.ritocco import bordo_portato, maschere
from officina.web import causa_dell_errore as causa
from officina.web import due_sensi, prove_da_vicino, prove_del_bordo
from prove.test_causa_dell_errore import (  # noqa: F401
    _bravi,
    _corri,
    _prova,
    ogni_venti,
    pronto,
)

QUANTI, FINE = 31, 30


def _mappa(f: int, n: int = 320):
    x, y = numpy.meshgrid(numpy.arange(n, dtype=numpy.float32), numpy.arange(n, dtype=numpy.float32))
    a = 0.4 * f / FINE
    dx, dy = x - 160 - 0.8 * f, y - 160 + 0.5 * f
    return (numpy.float32(numpy.cos(a) * dx + numpy.sin(a) * dy + 160),
            numpy.float32(-numpy.sin(a) * dx + numpy.cos(a) * dy + 160))


@pytest.fixture(scope="module")
def scena():
    caso = numpy.random.default_rng(3)
    pelle = cv2.GaussianBlur(caso.normal(0, 1, (320, 320)).astype(numpy.float32), (0, 0), 7)
    pelle = 150 + 18 * pelle / pelle.std()
    y, x = numpy.mgrid[0:320, 0:320]
    intero = (x - 160) ** 2 / 70 ** 2 + (y - 160) ** 2 / 110 ** 2 < 1
    parte = intero & (y > 160)
    quadri, parti, interi = [], [], []
    for f in range(QUANTI):
        mx, my = _mappa(f)
        dentro = cv2.remap(intero.astype(numpy.float32), mx, my, cv2.INTER_LINEAR)
        quadro = cv2.remap(pelle, mx, my, cv2.INTER_LINEAR) * dentro + 60 * (1 - dentro)
        quadro += caso.normal(0, 4, quadro.shape)
        quadri.append(numpy.clip(quadro, 0, 255).astype(numpy.uint8))
        interi.append(dentro > 0.5)
        parti.append(cv2.remap(parte.astype(numpy.float32), mx, my, cv2.INTER_LINEAR) > 0.5)

    def chiudi(piena):
        return maschere.comprimi(piena, (0, 0), 320, 320)

    return quadri, list(map(chiudi, parti)), list(map(chiudi, interi))


def _errore(vera: bytes, vista: bytes | None) -> tuple[float, float]:
    a = maschere.intera(maschere.apri(vera))
    b = maschere.intera(maschere.apri(vista)) if vista else numpy.zeros_like(a)
    return (b & ~a).sum() / a.sum(), (a & ~b).sum() / a.sum()


def _unite(scena, modo, base=None, note=None):
    quadri, parti, interi = scena
    note = note or {0: parti[0], FINE: parti[FINE]}
    letti = [f for f in range(QUANTI) if f not in note]
    sensi, arrivi = prove_del_bordo.porta(note, letti, lambda f: quadri[f])
    return arrivi, prove_del_bordo.unisci(modo, base or dict(enumerate(interi)), sensi, arrivi,
                                          note, letti)


@pytest.mark.parametrize("modo", [prove_del_bordo.VICINO, prove_del_bordo.FUSO,
                                  prove_del_bordo.SICURO])
def test_il_taglio_segue_la_pelle_dove_non_c_e_nessun_bordo(scena, modo):
    arrivi, unite = _unite(scena, modo)
    assert max(arrivi[0, FINE]) <= prove_del_bordo.MANGIA
    errori = [_errore(scena[1][f], unite[f]) for f in unite]
    assert _errore(scena[1][15], scena[2][15])[0] > 0.8
    assert max(e[0] for e in errori) < 0.06 and max(e[1] for e in errori) < 0.03


def test_un_tratto_che_mangerebbe_la_sagoma_nota_non_si_taglia(scena):
    _, parti, interi = scena
    note = {0: parti[0], FINE: interi[FINE]}
    arrivi, unite = _unite(scena, prove_del_bordo.SICURO, note=note)
    avanti, indietro = arrivi[0, FINE]
    assert avanti > 0.3 and indietro <= prove_del_bordo.MANGIA
    assert unite[3] == interi[3]


def test_dove_sam_non_trova_si_usa_la_sagoma_portata_solo_se_richiesto(scena):
    base = dict(enumerate(scena[2])) | {4: b""}
    assert not _unite(scena, prove_del_bordo.SICURO, base)[1][4]
    ripescata = _unite(scena, prove_del_bordo.RIPESCA, base)[1][4]
    assert max(_errore(scena[1][4], ripescata)) < 0.05
    assert prove_del_bordo.inventati({4: b"", 5: b"x"}, {4: b"y", 5: b"y"}, [4, 5]) == 1


def test_fuori_dalle_sagome_note_si_porta_in_un_senso_solo(scena):
    quadri, parti, _ = scena
    letti = [f for f in range(QUANTI) if f != 15]
    sensi, arrivi = prove_del_bordo.porta({15: parti[15], 20: b""}, letti, lambda f: quadri[f])
    assert not arrivi and set(sensi[0]) == set(range(16, QUANTI)) - {20}
    assert set(sensi[1]) == set(range(15))
    assert max(_errore(parti[10], sensi[1][10])) < 0.05


def test_la_prova_porta_il_bordo_senza_guardare_le_nascoste(
        pronto, monkeypatch, ogni_venti):  # noqa: F811
    prova, al_clic = _prova(pronto, _bravi(), monkeypatch, causa=True)
    viste, aperti = [], []

    class FilmatoFinto:
        def __init__(self, percorso, lato, fermati):
            aperti.append(lato)

        def quadro(self, f):
            return numpy.zeros((32, 32, 3), numpy.uint8)

    def porta(note, letti, quadro, controlla):
        viste.append((dict(note), list(letti)))
        quadro(letti[0])
        return [{}, {}], {(0, 20): (0.0, 0.2)}

    monkeypatch.setattr("officina.ritocco.filmato.Filmato", FilmatoFinto)
    monkeypatch.setattr(prove_del_bordo, "porta", porta)
    monkeypatch.setattr(prove_da_vicino, "arrivato", lambda due: True)
    fatto = _corri(prova, pronto)["causa"]
    assert len(viste) == 2 and aperti == [bordo_portato.LATO]
    assert set(viste[0][0]) == {0, 20, 40} < set(viste[1][0])
    assert all(not set(note) & set(letti) for note, letti in viste)
    dati = fatto[prove_del_bordo.PORTATO]
    assert set(dati) == {prove_del_bordo.POCHE, prove_del_bordo.TANTE}
    assert dati[prove_del_bordo.POCHE]["reggono"] == 1
    assert set(dati[prove_del_bordo.POCHE]["modi"]) == set(prove_del_bordo.MODI)
    assert prova._fra_le_altre is None and prove_da_vicino.ALTRE in fatto
    testo = "\n".join(causa.dettagli(fatto))
    assert "bordo portato, più sagome" in testo and "altre sagome, controprova" in testo
    assert "ingrandito" not in testo and " · inventati " in testo
    al_clic.chiamate.clear()
    assert _corri(prova, pronto)["causa"] == fatto and not al_clic.chiamate and len(viste) == 2


def test_il_bordo_di_un_quadretto_non_conta_ma_un_pezzo_perso_si():
    vera = numpy.zeros((100, 100), bool)
    vera[40:60, 40:60] = True
    larga = numpy.zeros_like(vera)
    larga[38:62, 38:62] = True
    assert prove_da_vicino.oltre_il_bordo((vera, larga), 0.0)["troppo"] == pytest.approx(0.44)
    assert prove_da_vicino.oltre_il_bordo((vera, larga), 3.0)["iou"] == 1.0
    mezza = vera.copy()
    mezza[50:] = False
    assert prove_da_vicino.oltre_il_bordo((vera, mezza), 3.0)["manca"] > 0.3
    assert prove_da_vicino.oltre_il_bordo(None, 3.0)["manca"] == 1.0


def test_le_minuscole_si_riconoscono_dalle_vicine():
    aree = {f: (0.01, 0.1) for f in range(10)}
    aree[4] = (0.001, 0.02)
    assert prove_da_vicino.minuscole(aree) == {4}


def test_le_altre_partenze_si_provano_solo_dove_il_metodo_e_arrivato():
    def voto(troppo, manca):
        return {"modi": {f"{due_sensi.SCELTA}, {due_sensi.SENZA}": {
            "tutti": {"troppo": troppo, "manca": manca}}}}

    assert prove_da_vicino.arrivato(voto(0.0142, 0.0195))
    assert not prove_da_vicino.arrivato(voto(0.0142, 0.031))
    assert not prove_da_vicino.arrivato(voto(0.056, 0.02)) and not prove_da_vicino.arrivato(None)
