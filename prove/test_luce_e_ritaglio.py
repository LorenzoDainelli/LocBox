from __future__ import annotations

import io
import json

import numpy
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from officina.archivio.database import adesso, tutti, uno
from officina.importazione import impronta
from officina.importazione.motore import Motore
from officina.ritocco import copia, elenco, luce, ritagli
from prove.test_ritocco import ALTA, LARGA, ZONA_A, _file_di, _jpeg, _maschera
from prove.test_ritocco_strumento import _pezzo, _scatto_di

ZERO = dict.fromkeys(luce.VOCI, 0)
CHIARA = {**ZERO, "luce": 60, "colore": 20}
META = {"x": 0.25, "y": 0.25, "w": 0.5, "h": 0.5, "a": 0}
JSON = {"accept": "application/json"}


def _alla_svg(rgb, v):
    r = [x / 255 for x in rgb]
    esponente = 1 / (1 + v["ombre"] / 110 + (v["ombre"] / -400 if v["ombre"] < 0 else 0))
    b, t, c = 1 + v["luce"] / 200, v["calore"] / 500, 1 + v["contrasto"] / 140
    r = [min(1, x ** esponente) for x in r]
    r = [min(1, x * k) for x, k in zip(r, (b * (1 + t), b, b * (1 - t)), strict=True)]
    r = [min(1, max(0, x * c + (1 - c) / 2)) for x in r]
    s = 1 + v["colore"] / 100
    matrice = ((.213 + .787 * s, .715 - .715 * s, .072 - .072 * s),
               (.213 - .213 * s, .715 + .285 * s, .072 - .072 * s),
               (.213 - .213 * s, .715 - .715 * s, .072 + .928 * s))
    return [255 * min(1, max(0, sum(m * x for m, x in zip(riga, r, strict=True))))
            for riga in matrice]


@pytest.fixture
def cartella(tmp_path):
    dove = tmp_path / "foto"
    _jpeg(dove / "2016" / "piccola.jpg")
    return dove


@pytest.fixture
def importato(archivio, cartella):
    motore = Motore(archivio)
    motore.prepara([cartella])
    motore.esegui()
    return archivio


@pytest.fixture
def cliente(importato):
    from officina.web.server import app

    return TestClient(app, client=("127.0.0.1", 51000))


def _file(archivio) -> int:
    return _file_di(archivio, "piccola.jpg")


def _salva(cliente, file_id, pezzi=(), **altro):
    return cliente.post(f"/api/ritocco/{file_id}/salva", headers=JSON, json={
        "larghezza": LARGA, "altezza": ALTA, "pezzi": list(pezzi), **altro})


def _pixel(percorso) -> numpy.ndarray:
    with Image.open(percorso) as foto:
        return numpy.asarray(foto.convert("RGB")).astype(float)


@pytest.mark.parametrize("valori", [
    {**ZERO, "luce": 55}, {**ZERO, "ombre": -80}, {**ZERO, "ombre": 90},
    {**ZERO, "contrasto": 70}, {**ZERO, "colore": -100}, {**ZERO, "calore": 100},
    {"luce": -30, "ombre": 40, "contrasto": -50, "colore": 80, "calore": -60}])
def test_la_luce_e_la_stessa_dell_anteprima(valori):
    caso = numpy.random.default_rng(3).integers(0, 256, (600, 4, 3), dtype=numpy.uint8)
    fatta = luce.sui_pixel(caso, valori)
    for y in range(0, 600, 37):
        attesa = _alla_svg(caso[y, 1], valori)
        assert numpy.abs(fatta[y, 1] - numpy.array(attesa)).max() <= 0.51


def test_a_zero_la_luce_non_cambia_un_pixel_e_a_sedici_bit_non_perde_livelli():
    tutti_i_toni = numpy.arange(65536, dtype=numpy.uint16).reshape(256, 256, 1).repeat(3, 2)
    assert (luce.sui_pixel(tutti_i_toni, ZERO) == tutti_i_toni).all()
    chiara = luce.sui_pixel(tutti_i_toni, {**ZERO, "luce": 20})
    assert len(numpy.unique(chiara)) > 50000


def test_i_ritocchi_a_otto_bit_non_abbassano_il_resto():
    fondo = numpy.full((4, 4, 3), 30001, numpy.uint16)
    prima = Image.new("RGB", (4, 4), (117, 117, 117))
    dopo = prima.copy()
    dopo.putpixel((1, 2), (10, 20, 30))
    unita = luce.profonda_con_i_ritocchi(fondo, prima, dopo)
    assert unita[2, 1].tolist() == [2570, 5140, 7710]
    assert (numpy.delete(unita.reshape(-1, 3), 9, 0) == 30001).all()


def test_ritagliare_senza_girare_tiene_i_pixel_esatti():
    caso = Image.fromarray(numpy.random.default_rng(1).integers(
        0, 256, (64, 96, 3), dtype=numpy.uint8))
    fatta = numpy.asarray(ritagli.ritaglia(caso, META))
    assert (fatta == numpy.asarray(caso)[16:48, 24:72]).all()


@pytest.mark.parametrize("angolo", [-15, -3.2, 0.4, 7, 15])
def test_girata_non_ha_angoli_neri_e_gira_dalla_parte_giusta(angolo):
    bianca = Image.new("RGB", (300, 200), "white")
    fatta = numpy.asarray(ritagli.ritaglia(
        bianca, {"x": 0, "y": 0, "w": 1, "h": 1, "a": angolo}))
    assert fatta.min() == 255
    segnata = Image.new("RGB", (300, 200))
    segnata.putpixel((150, 60), (255, 255, 255))
    taglio = {"x": 0.2, "y": 0.2, "w": 0.6, "h": 0.6, "a": angolo}
    girata = numpy.asarray(ritagli.ritaglia(segnata, taglio))[..., 0]
    y, x = numpy.unravel_index(girata.argmax(), girata.shape)
    radianti = numpy.radians(angolo)
    assert abs((x + .5 - girata.shape[1] / 2) - 39.5 * numpy.sin(radianti)) < 1.5
    assert abs((y + .5 - girata.shape[0] / 2) + 39.5 * numpy.cos(radianti)) < 1.5


def test_la_luce_si_salva_si_ritrova_e_si_toglie_bit_per_bit(cliente, importato, cartella):
    file_id, foto = _file(importato), cartella / "2016" / "piccola.jpg"
    prima = impronta.del_file(foto)
    risposta = _salva(cliente, file_id, luce=CHIARA)
    assert risposta.status_code == 200, risposta.text
    assert impronta.del_file(foto) != prima
    assert impronta.del_file(foto.parent / "Originali" / "piccola.jpg") == prima
    assert cliente.get(f"/api/ritocco/{file_id}/pronto").json()["luce"] == CHIARA
    voci = cliente.get(f"/api/ritocchi/{file_id}").json()["ritocchi"]
    assert [v["titolo"] for v in voci] == ["Luce cambiata"]
    assert voci[0]["dettaglio"] == "luminosità +60 · colore +20"
    senza = Image.open(io.BytesIO(cliente.get(f"/api/ritocco/{file_id}/senza-luce").content))
    vera = _pixel(foto.parent / "Originali" / "piccola.jpg")
    assert numpy.abs(numpy.asarray(senza).astype(float) - vera).mean() < 3
    assert cliente.post(voci[0]["togli"], json={}).json()["ritocchi"] == []
    assert impronta.del_file(foto) == prima
    assert not (foto.parent / "Originali" / "piccola.jpg").exists()


def test_luce_e_pixelato_insieme_e_togliendo_il_pixelato_la_luce_resta(cliente, importato,
                                                                      cartella):
    file_id, foto = _file(importato), cartella / "2016" / "piccola.jpg"
    assert _salva(cliente, file_id, [_pezzo(_maschera(ZONA_A))], luce=CHIARA).status_code == 200
    ritocco = cliente.get(f"/api/ritocchi/{file_id}").json()["ritocchi"][0]
    assert cliente.post(f"/api/ritocco/togli/{ritocco['id']}", json={}).status_code == 200
    insieme = impronta.del_file(foto)
    voci = cliente.get(f"/api/ritocchi/{file_id}").json()["ritocchi"]
    assert [v["id"] for v in voci] == ["luce"]
    attesa = luce.sui_pixel(_pixel(foto.parent / "Originali" / "piccola.jpg")
                            .astype(numpy.uint8), CHIARA)
    assert numpy.abs(_pixel(foto) - attesa).mean() < 3
    assert copia.torna_con_la_luce(importato, file_id) == foto
    assert impronta.del_file(foto) == insieme
    copia.torna(importato, file_id)
    assert impronta.del_file(foto) != insieme
    copia.rifai(importato, file_id)
    assert impronta.del_file(foto) == insieme


def test_se_il_salvataggio_non_riesce_la_luce_di_prima_torna(importato, monkeypatch):
    file_id = _file(importato)
    copia.metti(importato, file_id, [], CHIARA)

    def rotto(*_, **__):
        raise OSError("disco pieno")

    monkeypatch.setattr(copia.metadati, "salva", rotto)
    with pytest.raises(OSError):
        copia.metti(importato, file_id, [], {**ZERO, "luce": -50})
    with importato.lettura() as connessione:
        assert luce.di_file(connessione, file_id) == CHIARA


def test_il_ritaglio_e_una_foto_nuova_e_l_originale_resta(cliente, importato, cartella):
    file_id, foto = _file(importato), cartella / "2016" / "piccola.jpg"
    da = _scatto_di(importato, file_id)
    prima = impronta.del_file(foto)
    with importato.scrittura() as connessione:
        connessione.execute("UPDATE scatti SET nota = 'al mare' WHERE id = ?", (da,))
        nodo = connessione.execute(
            "INSERT INTO nodi (nome, stato, creato_il) VALUES ('prova', 'attivo', ?)",
            (adesso(),)).lastrowid
        connessione.execute(
            "INSERT INTO etichette (scatto_id, nodo_id, stato, origine, creata_il) "
            "VALUES (?, ?, 'si', 'utente', ?)", (da, nodo, adesso()))
    risposta = _salva(cliente, file_id, luce=CHIARA, taglio=META)
    assert risposta.status_code == 200, risposta.text
    nuovo = risposta.json()["ritaglio"]
    fatta = foto.with_name("piccola (1).jpg")
    assert impronta.del_file(foto) == prima
    assert _pixel(fatta).shape == (32, 48, 3)
    with importato.lettura() as connessione:
        assert luce.di_file(connessione, file_id) is None
        vecchio, scatto = (uno(connessione, "SELECT * FROM scatti WHERE id = ?", n)
                           for n in (da, nuovo["scatto"]))
        assert scatto["nota"] == "al mare" and scatto["giorno"] == vecchio["giorno"]
        assert scatto["data_locale"] == vecchio["data_locale"]
        assert scatto["genere"] == "foto" == vecchio["genere"]
        assert [r["nodo_id"] for r in tutti(
            connessione, "SELECT nodo_id FROM etichette WHERE scatto_id = ?",
            nuovo["scatto"])] == [nodo]
    pagina = cliente.get(f"/scatto/{nuovo['scatto']}")
    assert "Ritagliata da una foto" in pagina.text
    assert "Foto ritagliata" in cliente.get("/ritocco/tagli").text
    assert _salva(cliente, file_id, luce=CHIARA, taglio=META).status_code != 200
    assert not foto.with_name("piccola (2).jpg").exists()


def test_il_ritaglio_si_annulla(cliente, importato, cartella, monkeypatch):
    file_id, foto = _file(importato), cartella / "2016" / "piccola.jpg"
    fatto = _salva(cliente, file_id, taglio=META).json()["ritaglio"]
    fatta = foto.with_name("piccola (1).jpg")

    def cestino(percorso):
        percorso.unlink()
        return True

    monkeypatch.setattr(ritagli.tagli, "_butta", cestino)
    risposta = cliente.post(f"/api/ritaglio/{fatto['scatto']}/annulla", json={})
    assert risposta.json() == {"fatto": True, "da": fatto["da"], "avviso": ""}
    assert not fatta.exists() and foto.exists()
    assert cliente.post(f"/api/ritaglio/{fatto['scatto']}/annulla", json={},
                        headers=JSON).status_code != 200
    assert _salva(cliente, file_id, taglio=META).status_code == 200


def test_il_ritaglio_tiene_le_parti_coperte(cliente, importato, cartella):
    file_id, foto = _file(importato), cartella / "2016" / "piccola.jpg"
    intero = {"x": 0, "y": 0, "w": 0.9, "h": 1, "a": 0}
    assert _salva(cliente, file_id, [_pezzo(_maschera(ZONA_A))], taglio=intero).status_code == 200
    x1, y1, x2, y2 = ZONA_A
    fatta = _pixel(foto.with_name("piccola (1).jpg"))[y1 + 2:y2 - 2, x1 + 2:x2 - 2]
    assert fatta.std() < 30 < _pixel(foto)[y1 + 2:y2 - 2, x1 + 2:x2 - 2].std()
    with importato.lettura() as connessione:
        assert elenco.di_file(connessione, file_id) == []


@pytest.mark.parametrize("altro", [
    {"luce": {"luce": 101}}, {"luce": {"altro": 1}}, {"luce": {"luce": True}},
    {"luce": {"luce": 1.5}}, {"taglio": {**META, "a": 16}}, {"taglio": {**META, "w": 0}},
    {"taglio": {**META, "x": "0"}}, {"taglio": {"x": 0}}, {}])
def test_quello_che_non_si_capisce_non_tocca_niente(cliente, importato, cartella, altro):
    foto = cartella / "2016" / "piccola.jpg"
    prima = impronta.del_file(foto)
    assert _salva(cliente, _file(importato), **altro).status_code >= 400
    assert impronta.del_file(foto) == prima and len(list(foto.parent.iterdir())) == 1


def test_togli_e_ritaglio_non_vanno_insieme(cliente, importato):
    pezzo = {**_pezzo(_maschera(ZONA_A)), "genere": "togli"}
    risposta = _salva(cliente, _file(importato), [pezzo], taglio=META)
    assert risposta.status_code >= 400 and "prima" in json.dumps(risposta.json())
