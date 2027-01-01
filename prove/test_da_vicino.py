from __future__ import annotations

import numpy
import pytest
from PIL import Image, ImageDraw

from officina.ritocco import da_vicino, due_pezzi, maschere, scelta, segui
from officina.ritocco.filmato import Filmato
from officina.web import causa_dell_errore as causa
from officina.web import due_sensi, prove_da_vicino
from prove.test_causa_dell_errore import (  # noqa: F401
    _bravi,
    _corri,
    _prova,
    ogni_venti,
    pronto,
)

LARGA, ALTA, QUANTI = 1920, 1080, 24


def _dove(f: int) -> tuple[int, int, int, int]:
    x, y = 300 + 40 * f, 400 + 6 * f
    return x, y, x + 60, y + 90


def _sagoma(f: int, larga: int = 1008, alta: int = 567) -> bytes:
    s = larga / LARGA
    x0, y0, x1, y1 = (round(v * s) for v in _dove(f))
    piena = numpy.zeros((alta, larga), dtype=bool)
    piena[y0:y1, x0:x1] = True
    return maschere.comprimi(piena, (0, 0), larga, alta)


def _iou(una: bytes, altra: bytes) -> float:
    a, b = (maschere.intera(maschere.apri(d)) for d in (una, altra))
    return (a & b).sum() / (a | b).sum()


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    import av

    percorso = tmp_path_factory.mktemp("v") / "v.mp4"
    with av.open(str(percorso), "w") as fuori:
        traccia = fuori.add_stream("mpeg4", rate=30)
        traccia.width, traccia.height, traccia.pix_fmt = LARGA, ALTA, "yuv420p"
        traccia.bit_rate = 20_000_000
        for f in range(QUANTI):
            quadro = Image.new("RGB", (LARGA, ALTA), "black")
            x0, y0, x1, y1 = _dove(f)
            ImageDraw.Draw(quadro).rectangle((x0, y0, x1 - 1, y1 - 1), fill="white")
            fuori.mux(traccia.encode(av.VideoFrame.from_image(quadro)))
        fuori.mux(traccia.encode())
    return percorso


def _finestre(trovate=None):
    note = {0: _sagoma(0), QUANTI - 1: _sagoma(QUANTI - 1)}
    trovate = {f: _sagoma(f) for f in range(QUANTI)} if trovate is None else trovate
    return da_vicino.finestre(note, trovate, QUANTI, 1008, 567)


def test_la_finestra_tiene_sempre_dentro_l_oggetto_e_non_esce_dal_quadro():
    for quali in (_finestre(), _finestre({})):
        assert len(quali) == QUANTI
        for f, (x, y, lato) in enumerate(quali):
            x0, y0, x1, y1 = (v * 1008 / LARGA for v in _dove(f))
            assert x <= x0 and y <= y0 and x1 <= x + lato and y1 <= y + lato
            assert x >= 0 and y >= 0 and x + lato <= 1008 and y + lato <= 567
    assert da_vicino.quanto_ingrandisce(_finestre(), 1008, 567) > 3


def test_dove_l_ia_ha_perso_l_oggetto_la_finestra_si_allarga():
    trovate = {f: _sagoma(f) if f < 6 else b"" for f in range(QUANTI)}
    assert _finestre(trovate)[14][2] > _finestre()[14][2]


def test_uno_scambio_enorme_non_sposta_la_finestra():
    piena = maschere.comprimi(numpy.ones((567, 1008), bool), (0, 0), 1008, 567)
    trovate = {f: piena if f in (9, 10) else _sagoma(f) for f in range(QUANTI)}
    prima, dopo = _finestre(), _finestre(trovate)
    assert max(abs(a[2] - b[2]) for a, b in zip(prima, dopo, strict=True)) < 40


def test_un_oggetto_minuscolo_si_ingrandisce_anche_con_briciole_buchi_e_misure_diverse():
    larga, alta, quanti = 1080, 1920, 400

    def sagoma(f, quanto=1, briciola=False):
        piena = numpy.zeros((alta, larga), bool)
        x, y = int(500 + 200 * numpy.sin(f / 40)), int(900 + 300 * numpy.cos(f / 60))
        piena[y:y + 25 * quanto, x:x + 65 * quanto] = True
        if briciola:
            piena[5:8, 5:8] = piena[1900:1903, 1000:1003] = True
        return maschere.comprimi(piena, (0, 0), larga, alta)

    note = {0: sagoma(0), 200: sagoma(200, 3), 399: sagoma(399)}
    intere = {f: sagoma(f) for f in range(quanti)}
    casi = ({f: sagoma(f, 1, True) for f in range(quanti)},
            {f: sagoma(f, 4) for f in range(quanti)},
            {f: dati for f, dati in intere.items() if f % 120 < 60}, {})
    attese = (6, 2.4, 3, 1.9)
    for trovate, almeno in zip(casi, attese, strict=True):
        quali = da_vicino.finestre(note, trovate, quanti, larga, alta)
        assert da_vicino.quanto_ingrandisce(quali, larga, alta) >= almeno
    come = da_vicino.come_sono(da_vicino.finestre(note, casi[0], quanti, larga, alta), note,
                               casi[0], larga, alta)
    assert come["sagome seguite"] == quanti and come["scartate perché enormi"] == 0
    assert come["buco più lungo"] == 0 and come["finestra di mezzo"] < 0.17


def test_un_oggetto_gia_grande_non_si_ingrandisce():
    piena = maschere.comprimi(numpy.ones((400, 600), bool), (100, 50), 1008, 567)
    assert da_vicino.finestre({0: piena}, {}, 5, 1008, 567) is None
    assert da_vicino.finestre({0: b""}, {}, 5, 1008, 567) is None


def test_un_oggetto_piccolo_in_due_pezzi_lontani_si_ingrandisce_lo_stesso():
    import numpy

    piena = numpy.zeros((567, 1008), dtype=bool)
    piena[260:290, 300:330] = piena[260:290, 610:640] = True
    note = {0: maschere.comprimi(piena, (0, 0), 1008, 567)}
    quali = da_vicino.finestre(note, {}, 1, 1008, 567)
    x, y, lato = quali[0]
    assert lato < 0.6 * 1008 and x <= 300 and x + lato >= 640 and y <= 260
    grande = da_vicino.quanto_e_grande(note, 1008, 567)
    assert grande["lato dell'oggetto"] == pytest.approx(0.337, abs=0.01)
    assert grande["riquadro pieno"] == pytest.approx(0.176, abs=0.01)


def test_se_non_serve_si_dice_lo_stesso_quanto_e_grande_e_quanto_pesa_il_bordo():
    righe = prove_da_vicino.righe({"ingrandito": {
        "non_serve": True, "come": {"riquadro pieno": 0.9},
        "bordo": {"primo giro, misura piena": {"tutti": {"iou": 0.5}}}}}, str)
    assert len(righe) == 3 and "non serve" in righe[0] and "riquadro pieno 0.9" in righe[1]
    assert "primo giro, misura piena, tutti" in righe[2]


def test_andata_e_ritorno_la_sagoma_resta_la_stessa():
    for f, finestra in enumerate(_finestre()):
        vicina = da_vicino.avvicina(maschere.intera(maschere.apri(_sagoma(f))), finestra)
        chiusa = maschere.comprimi(vicina, (0, 0), da_vicino.LATO, da_vicino.LATO)
        assert _iou(da_vicino.allontana(chiusa, finestra, 1008, 567), _sagoma(f)) > 0.97
    assert da_vicino.allontana(b"", (0, 0, 100), 1008, 567) == b""


class SeguitoreFinto:

    def __init__(self, _cartella=None):
        self.visti = []

    def accendi(self, _scheda):
        return "cuda"

    def dove(self):
        return "scheda"

    def segui(self, filmato, scelte, tratti, al_fotogramma, fermati, chiave, opzioni):
        self.visti.append((filmato, scelte, chiave, opzioni))
        for t in tratti:
            for f in range(t.inizio, t.fine + 1):
                luce = numpy.asarray(filmato.quadro(f).convert("L")) > 127
                al_fotogramma(f, t.da, maschere.comprimi(
                    luce, (0, 0), filmato.larghezza, filmato.altezza), 0.9)
        return QUANTI


def test_ingrandito_le_sagome_tornano_al_loro_posto_e_vedono_piu_dettaglio(video, monkeypatch):
    monkeypatch.setattr(segui, "Seguitore", SeguitoreFinto)
    chi = scelta.Sceglitore(video.parent)
    scelte = {0: _sagoma(0), QUANTI - 1: _sagoma(QUANTI - 1)}
    trovate: dict[int, bytes] = {}
    tratti = [segui.Tratto(0, 1, QUANTI - 2)]

    def al_fotogramma(f, _da, maschera, _sicurezza):
        trovate[f] = maschera

    quali = _finestre()
    chi.segui("k", video, scelte, tratti, True, al_fotogramma, opzioni={
        da_vicino.DA_VICINO: quali, due_pezzi.DUE_PEZZI: {0: _sagoma(1)}})
    filmato, sue, chiave, opzioni = chi._chi_segue.visti[0]
    assert set(trovate) == set(range(1, QUANTI - 1))
    assert min(_iou(trovate[f], _sagoma(f)) for f in trovate) > 0.93
    assert filmato.quadro(3).size == (da_vicino.LATO, da_vicino.LATO) and chiave != "k"
    assert da_vicino.DA_VICINO not in opzioni
    luce = numpy.asarray(filmato.quadro(0).convert("L")) > 127
    assert (luce & sue[0]).sum() / (luce | sue[0]).sum() > 0.93
    assert opzioni[due_pezzi.DUE_PEZZI][0].shape == (da_vicino.LATO, da_vicino.LATO)
    chi.segui("k", video, scelte, tratti, True, al_fotogramma,
              opzioni={da_vicino.DA_VICINO: quali})
    assert chi._chi_segue.visti[1][0] is filmato
    chi.segui("k", video, scelte, tratti, True, al_fotogramma)
    assert isinstance(chi._chi_segue.visti[2][0], Filmato)
    assert chi._chi_segue.visti[2][2:] == ("k", None)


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


def test_la_prova_misura_ingrandito_e_con_altre_partenze_senza_guardare_le_nascoste(
        pronto, monkeypatch, ogni_venti):  # noqa: F811
    prova, al_clic = _prova(pronto, _bravi(), monkeypatch, causa=True)
    viste = []
    finte = [(10.0, 10.0, 50.0)] * int(pronto["video"][3]["quanti"])

    def finestre(note, trovate, quanti, larga, alta):
        viste.append((dict(note), quanti, larga, alta))
        return finte

    monkeypatch.setattr(da_vicino, "finestre", finestre)
    monkeypatch.setattr(prove_da_vicino, "arrivato", lambda due: True)
    fatto = _corri(prova, pronto)["causa"]
    assert set(viste[0][0]) == {0, 20, 40}
    dentro = [c for c in al_clic.chiamate if da_vicino.DA_VICINO in (c["opzioni"] or {})]
    assert len(dentro) >= 4 and all(set(c["scelte"]) == {0, 20, 40} for c in dentro)
    assert prova._fra_le_altre is None
    sensi = fatto[prove_da_vicino.INGRANDITO]["sensi"]["modi"]
    assert f"{due_sensi.SCELTA}, {due_sensi.SENZA}" in sensi
    assert not any(due_sensi.MISURATO in nome for nome in sensi)
    bordo = fatto[prove_da_vicino.INGRANDITO]["bordo"]
    assert "primo giro, misura piena" in bordo and len(bordo) >= 6
    altre = [c for c in al_clic.chiamate if not set(c["scelte"]) & {0, 20, 40}]
    assert altre and prove_da_vicino.ALTRE in fatto
    testo = "\n".join(causa.dettagli(fatto))
    assert " · volte 2.0" in testo and "altre sagome, controprova" in testo
    al_clic.chiamate.clear()
    assert _corri(prova, pronto)["causa"] == fatto and not al_clic.chiamate


def test_le_altre_partenze_si_provano_solo_dove_il_metodo_e_arrivato():
    def voto(troppo, manca):
        return {"modi": {f"{due_sensi.SCELTA}, {due_sensi.SENZA}": {
            "tutti": {"troppo": troppo, "manca": manca}}}}

    assert prove_da_vicino.arrivato(voto(0.0142, 0.0195))
    assert not prove_da_vicino.arrivato(voto(0.0142, 0.031))
    assert not prove_da_vicino.arrivato(voto(0.056, 0.02)) and not prove_da_vicino.arrivato(None)
