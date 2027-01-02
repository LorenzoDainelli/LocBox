from __future__ import annotations

import io
import time
import zipfile

import av
import numpy
import pytest
from PIL import Image

from officina.sicuro.dall_archivio import InMemoria
from officina.snap import confronto, cuciture
from prove.test_snap_nel_browser import nuova, preparati  # noqa: F401
from prove.test_snap_sistemati import _strato, esportati  # noqa: F401

LARGA, ALTA = 288, 512


def _scena(seme=3, larga=LARGA + 80):
    a_caso = numpy.random.default_rng(seme)
    somma = numpy.zeros((ALTA, larga, 3), numpy.float32)
    for passo in (4, 9, 30):
        rumore = a_caso.integers(0, 255, (ALTA // passo, larga // passo, 3), dtype=numpy.uint8)
        somma += numpy.asarray(Image.fromarray(rumore).resize((larga, ALTA), 3), numpy.float32) / 3
    return somma.astype(numpy.uint8)


def _jpeg(immagine, qualita):
    fuori = io.BytesIO()
    immagine.save(fuori, "JPEG", quality=qualita)
    return fuori.getvalue()


def _letta(dati):
    return Image.open(io.BytesIO(dati)).convert("RGB")


def _video(quadri, crf):
    fuori = io.BytesIO()
    with av.open(fuori, "w", format="mp4") as dentro:
        traccia = dentro.add_stream("libx264", rate=15, options={"crf": str(crf), "preset": "veryfast"})
        traccia.width, traccia.height, traccia.pix_fmt = LARGA, ALTA, "yuv420p"
        for quadro in quadri:
            for p in traccia.encode(av.VideoFrame.from_ndarray(quadro, format="rgb24")):
                dentro.mux(p)
        for p in traccia.encode():
            dentro.mux(p)
    return fuori.getvalue()


def _quadri(seme=3):
    scena = _scena(seme)
    return [numpy.ascontiguousarray(scena[:, k * 2:k * 2 + LARGA]) for k in range(30)]


@pytest.fixture(scope="module")
def foto():
    return Image.fromarray(_scena(larga=LARGA))


@pytest.mark.parametrize(("prima", "dopo"), [(95, 60), (85, 80), (70, 80)])
def test_si_capisce_quale_foto_viene_dall_altra(foto, prima, dopo):
    madre = _jpeg(foto, prima)
    figlia = _jpeg(_letta(madre), dopo)
    assert confronto.foto(figlia, madre)["esito"] == confronto.NUOVO
    assert confronto.foto(madre, figlia)["esito"] == confronto.VECCHIO


def test_le_foto_uguali_restano_le_tue(foto):
    dati = _jpeg(foto, 85)
    assert confronto.foto(dati, dati)["esito"] == confronto.IDENTICO
    con_data = io.BytesIO()
    esatta = _letta(dati)
    esatta.save(con_data, "PNG")
    assert confronto.foto(con_data.getvalue(), dati)["esito"] == confronto.STESSE
    assert confronto.foto(_jpeg(esatta, 100), dati)["esito"] == confronto.PARI


def test_una_foto_ingrandita_non_sembra_migliore(foto):
    piccola = foto.resize((LARGA // 3, ALTA // 3)).resize((LARGA * 2, ALTA * 2))
    assert confronto.foto(_jpeg(piccola, 95), _jpeg(foto, 88))["esito"] == confronto.NUOVO
    solo_larga = foto.resize((LARGA * 2, ALTA * 2))
    assert confronto.foto(_jpeg(solo_larga, 95), _jpeg(foto, 95))["esito"] == confronto.PARI
    assert confronto.foto(_jpeg(foto.crop((0, 0, LARGA, LARGA)), 90),
                          _jpeg(foto, 90))["esito"] == confronto.TAGLIATO


def test_la_scritta_non_conta_nel_confronto(foto):
    from officina.snap.prepara import con_la_scritta

    madre, strato = _jpeg(foto, 90), _strato(LARGA, ALTA)
    vecchia = _jpeg(con_la_scritta(_letta(madre), strato), 75)
    assert confronto.foto(vecchia, madre, strato)["esito"] == confronto.NUOVO


def _con_una_riga(immagine, fascia=True, testo="ciao"):
    from PIL import ImageDraw, ImageFont

    fatta = immagine.convert("RGB").copy()
    penna = ImageDraw.Draw(fatta, "RGBA")
    larga, alta = fatta.size
    if fascia:
        penna.rectangle((0, alta * 0.6, larga, alta * 0.655), fill=(0, 0, 0, 140))
    penna.text((larga / 2, alta * 0.627), testo, fill=(255, 255, 255, 255), anchor="mm",
               font=ImageFont.load_default(size=alta * (0.03 if fascia else 0.05)))
    return fatta


@pytest.mark.parametrize("fascia", [True, False])
@pytest.mark.parametrize("scala", [1, 2])
def test_se_la_scritta_sta_in_una_sola_non_si_dice_quale_e_meglio(foto, fascia, scala):
    grande = foto.resize((LARGA * scala, ALTA * scala))
    senza, con = _jpeg(grande, 90), _jpeg(_con_una_riga(foto, fascia), 70)
    assert confronto.foto(con, senza)["esito"] == confronto.SCRITTA
    assert confronto.foto(senza, con)["esito"] == confronto.SCRITTA


def test_la_stessa_scritta_fusa_in_tutte_e_due_si_confronta(foto):
    madre = _jpeg(_con_una_riga(foto), 90)
    assert confronto.foto(_jpeg(_letta(madre), 60), madre)["esito"] == confronto.NUOVO


def test_un_video_senza_la_scritta_non_e_meglio():
    con = [numpy.asarray(_con_una_riga(Image.fromarray(q))) for q in _quadri()]
    detto = confronto.video(InMemoria(_video(con, 30)), [InMemoria(_video(_quadri(), 18))], {})
    assert detto["esito"] == confronto.SCRITTA


def test_un_video_unito_senza_ricomprimere_ha_le_stesse_immagini():
    pezzi = [_video(_quadri(3), 20), _video(_quadri(4), 20)]
    unito = io.BytesIO()
    cuciture.attacca([InMemoria(p) for p in pezzi], unito)
    detto = confronto.video(InMemoria(unito.getvalue()), [InMemoria(p) for p in pezzi], {})
    assert detto["esito"] == confronto.STESSE and detto["uguali"] == 1


def test_un_video_ricompresso_perde_e_uno_ben_ricompresso_e_pari():
    buono = _video(_quadri(), 18)
    with av.open(io.BytesIO(buono)) as dentro:
        letti = [q.to_ndarray(format="rgb24") for q in dentro.decode(video=0)]
    rovinato, quasi = _video(letti, 38), _video(letti, 12)
    esito = lambda a, b: confronto.video(InMemoria(a), [InMemoria(b)], {})["esito"]
    assert esito(rovinato, buono) == confronto.NUOVO
    assert esito(buono, rovinato) == confronto.VECCHIO
    assert esito(quasi, buono) == confronto.PARI


def test_parte_da_solo_non_cambia_niente_e_lo_dice_nei_dettagli(archivio_pieno, preparati):  # noqa: F811
    from officina.web import confronto_snap

    domanda = "SELECT id, impronta, dimensione FROM file_media ORDER BY id"
    with archivio_pieno.lettura() as connessione:
        prima = [tuple(r) for r in connessione.execute(domanda)]
    confronto_snap.lavoro.aspetta_che_finisca(30)
    assert confronto_snap.lavoro.guasto == ""
    testo = preparati.post("/api/dettagli-tecnici", json={"pagina": "/snap"}).json()["testo"]
    assert "misurati 1 di 1 · sta lavorando: no · saltati 0" in testo
    assert "foto senza scritta: 1\n" in testo and "più grande il vecchio: 1" in testo
    assert "scaricata" not in testo and ".jpg" not in testo and "b~" not in testo
    assert not confronto_snap.parti(archivio_pieno)
    with archivio_pieno.lettura() as connessione:
        assert [tuple(r) for r in connessione.execute(domanda)] == prima


def test_i_dettagli_dicono_ogni_guasto_senza_nomi(archivio_pieno, preparati, monkeypatch, tmp_path):  # noqa: F811
    from officina.snap import prepara
    from officina.web import snap

    testo = preparati.post("/api/dettagli-tecnici", json={"pagina": "/snap"}).json()["testo"]
    assert "leggere gli zip: esito finito" in testo and "snap trovati: zip o cartelle 1" in testo
    assert "video per numero di pezzi: " in testo and "guasti: 0" in testo

    def si_rompe(*altro):
        raise ValueError("C:/foto private/segreta.jpg")

    monkeypatch.setattr(prepara, "prepara", si_rompe)
    with archivio_pieno.scrittura() as connessione:
        connessione.execute("UPDATE snap SET scelta = 'si' WHERE id = (SELECT min(id) FROM snap)")
    preparati.post("/api/snap/arrivo", data={"percorso": str(tmp_path / "cartella mia")})
    assert preparati.post("/api/snap/importa").status_code == 200
    snap.lavoro.aspetta_che_finisca(20)
    testo = preparati.post("/api/dettagli-tecnici", json={"pagina": "/snap"}).json()["testo"]
    assert "salvare gli snap: esito finito" in testo and "tornati in dubbio 1" in testo
    assert "1 volte · snap non salvato · ValueError · " in testo
    for privato in ("segreta", "private", str(tmp_path), "cartella mia", ".jpg", "b~"):
        assert privato not in testo


def _guasta(zip_, nome):
    with zipfile.ZipFile(zip_) as chiuso:
        info = next(i for i in chiuso.infolist() if nome in i.filename)
        inizio = info.header_offset + 30 + len(info.filename.encode()) + 30
    dati = bytearray(zip_.read_bytes())
    for k in range(inizio, inizio + 30):
        dati[k] ^= 0xFF
    zip_.write_bytes(bytes(dati))


def test_un_file_rovinato_nello_zip_non_ferma_gli_altri(esportati, tmp_path):  # noqa: F811
    from officina.snap import prepara

    sano = prepara.progetta([esportati])
    arrivo = tmp_path / "x.zip"
    with zipfile.ZipFile(arrivo, "w") as chiuso:
        for file in esportati.rglob("*"):
            if file.is_file():
                info = zipfile.ZipInfo(str(file.relative_to(esportati)), time.gmtime(file.stat().st_mtime)[:6])
                chiuso.writestr(info, file.read_bytes())
    _guasta(arrivo, "media~m1")
    piano = prepara.progetta([arrivo])
    assert len(piano.snap) == len(sano.snap) and len(piano.guasti) == 1
    assert sum("non si legge" in s.dubbi for s in piano.snap) == 1
    _guasta(arrivo, "-overlay")
    piano = prepara.progetta([arrivo])
    assert len(piano.snap) == len(sano.snap)
    assert next(s for s in piano.snap if s.pezzi[0].dove == "memories").dubbi == ["scritta"]
    assert piano.lettura["file"] >= sum(v for k, v in piano.lettura.items() if k.startswith("ruolo"))


def test_se_uno_non_si_salva_gli_altri_si_salvano(archivio_pieno, preparati, monkeypatch, tmp_path):  # noqa: F811
    from officina.snap import prepara
    from officina.web import snap

    vero, giri = prepara.prepara, []

    def uno_si_rompe(*altro):
        giri.append(1)
        if len(giri) == 1:
            raise ValueError("rotto")
        return vero(*altro)

    monkeypatch.setattr(prepara, "prepara", uno_si_rompe)
    with archivio_pieno.scrittura() as connessione:
        connessione.execute("UPDATE snap SET scelta = 'si' WHERE id IN (SELECT id FROM snap "
                            "WHERE unito_a IS NULL ORDER BY id LIMIT 2)")
    preparati.post("/api/snap/arrivo", data={"percorso": str(tmp_path / "qui")})
    preparati.post("/api/snap/importa")
    snap.lavoro.aspetta_che_finisca(30)
    come = preparati.get("/api/snap").json()
    assert (come["guasto"], come["ultimi"], come["tornati"]) == ("", 1, 1)
    with archivio_pieno.lettura() as connessione:
        assert connessione.execute("SELECT count(*) FROM snap WHERE rovinato = 1 "
                                   "AND scelta IS NULL").fetchone()[0] == 1


def test_una_miniatura_rovinata_non_ferma_la_lettura(archivio_pieno):
    from officina.snap import gia_presenti

    with archivio_pieno.lettura() as connessione:
        nome = connessione.execute("SELECT miniatura FROM file_media WHERE miniatura IS NOT NULL "
                                   "LIMIT 1").fetchone()[0]
    sane = len(gia_presenti.leggi(archivio_pieno).scatti)
    archivio_pieno.scrivi_miniatura(nome, b"non e' una foto")
    guasti = []
    assert len(gia_presenti.leggi(archivio_pieno, guasto=guasti.append).scatti) == sane - 1
    assert len(guasti) == 1


def test_due_copie_uguali_insieme_non_si_scontrano(archivio_pieno):
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(8) as insieme:
        for giro in range(40):
            nome = archivio_pieno.nome_miniatura(f"snap:{giro}", 640)
            fatti = [insieme.submit(archivio_pieno.scrivi_miniatura, nome, b"x" * 50_000) for _ in range(8)]
            assert all(f.result() for f in fatti)
            assert archivio_pieno.leggi_miniatura(nome) == b"x" * 50_000
