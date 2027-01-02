from __future__ import annotations

import io
import itertools
import json
import os
import shutil
import time
import zipfile

import av
import numpy
import pytest
from PIL import Image

from officina.errori import ErroreOfficina
from officina.importazione import metadati
from officina.snap import cuciture, esportazione, gia_presenti, prepara, scelta

LARGA, ALTA, RITMO = 96, 160, 10
T = 1_700_000_000
ROSSO = (250, 20, 20, 255)


def _scena(seme):
    a_caso = numpy.random.default_rng(seme)
    piccola = a_caso.integers(0, 255, (24, 160, 3), dtype=numpy.uint8)
    return numpy.asarray(Image.fromarray(piccola).resize((1600, 240), 3))


def _video(percorso, scena, da, secondi, larga=LARGA, alta=ALTA):
    with av.open(str(percorso), "w", format="mp4") as fuori:
        traccia = fuori.add_stream("libx264", rate=RITMO, options={"preset": "ultrafast", "crf": "12"})
        traccia.width, traccia.height, traccia.pix_fmt = larga, alta, "yuv420p"
        suono = fuori.add_stream("aac", rate=44100)
        for n in range(round(secondi * RITMO)):
            x = round((da + n / RITMO) * 20)
            quadro = Image.fromarray(scena[20:20 + ALTA, x:x + LARGA]).resize((larga, alta))
            for p in traccia.encode(av.VideoFrame.from_image(quadro)):
                fuori.mux(p)
        for p in traccia.encode():
            fuori.mux(p)
        for k in range(int(secondi * 44100) // 1024):
            onda = av.AudioFrame.from_ndarray(numpy.zeros((2, 1024), numpy.float32), "fltp", "stereo")
            onda.rate, onda.pts = 44100, k * 1024
            for p in suono.encode(onda):
                fuori.mux(p)
        for p in suono.encode():
            fuori.mux(p)


def _strato(larga=LARGA * 2, alta=ALTA * 2):
    foglio = Image.new("RGBA", (larga, alta), (0, 0, 0, 0))
    foglio.paste(ROSSO, (0, alta // 2, larga, alta // 2 + alta // 8))
    scritto = io.BytesIO()
    foglio.save(scritto, "PNG")
    return scritto.getvalue()


@pytest.fixture(scope="module")
def esportati(tmp_path_factory):
    radice = tmp_path_factory.mktemp("snap") / "export"
    chat, ricordi = radice / "chat_media", radice / "memories"
    chat.mkdir(parents=True)
    ricordi.mkdir()
    (radice / "json").mkdir()
    voci, per_codice = [], []

    def metti(nome, quando, mio=True, dove=chat):
        os.utime(dove / nome, (T + quando, T + quando))
        voci.append({"Media Type": "VIDEO", "IsSender": mio,
                     "Created(microseconds)": (T + quando) * 1000})

    una, due = _scena(1), _scena(2)
    for nome, scena, da, lungo, quando in (
            ("c", una, 0, 10, 0), ("a", una, 10, 10, 0), ("b", una, 20, 4, 1),
            ("e", due, 0, 10, 2), ("d", due, 10, 3, 3)):
        _video(chat / f"2023-11-14_b~{nome * 24}.mp4", scena, da, lungo)
        metti(f"2023-11-14_b~{nome * 24}.mp4", quando)
    (chat / f"2023-11-14_b~{'z' * 24}.mp4").write_bytes(
        (chat / f"2023-11-14_b~{'d' * 24}.mp4").read_bytes())
    metti(f"2023-11-14_b~{'z' * 24}.mp4", 900)
    _video(chat / "2023-11-14_media~m1.mp4", _scena(3), 0, 2)
    metti("2023-11-14_media~m1.mp4", 5000, False)
    (chat / "2023-11-14_overlay~o1.png").write_bytes(_strato())
    metti("2023-11-14_overlay~o1.png", 5000, False)
    Image.fromarray(una[20:180, :96]).save(ricordi / "2023-11-14_r1-main.jpg")
    metti("2023-11-14_r1-main.jpg", 7000, dove=ricordi)
    (ricordi / "2023-11-14_r1-overlay.png").write_bytes(_strato())
    metti("2023-11-14_r1-overlay.png", 7000, dove=ricordi)
    Image.fromarray(due[20:180, :96]).save(chat / f"2023-11-14_b~{'f' * 24}.jpg")
    metti(f"2023-11-14_b~{'f' * 24}.jpg", 8000)
    per_codice.append({"Media Type": "MEDIA", "IsSender": False, "Created": "2023-11-15 10:00:00 UTC",
                       "Media IDs": f"b~{'f' * 24}"})
    (radice / "json/snap_history.json").write_text(json.dumps({"chi": voci}))
    (radice / "json/chat_history.json").write_text(json.dumps({"chi": per_codice}))
    return radice


@pytest.fixture(scope="module")
def piano(esportati, tmp_path_factory):
    return prepara.progetta([esportati])


def test_i_pezzi_si_uniscono_in_ordine_e_due_video_di_fila_restano_due(piano):
    lunghi = [[p.codice[2] for p in s.pezzi] for s in piano.snap if len(s.pezzi) > 1]
    assert lunghi == [["c", "a", "b"], ["e", "d"]]
    assert piano.conti() == {"snap": 5, "foto": 2, "video": 3, "uniti": 2, "con la scritta": 2,
                             "da guardare": 0, "copie tolte": 1, "scritte senza snap": 0}


def test_le_date_e_di_chi_sono_vengono_dai_messaggi(piano):
    foto = next(s for s in piano.snap if s.pezzi[0].codice == f"b~{'f' * 24}")
    assert foto.mio is False and foto.quando == 1_700_042_400
    assert next(s for s in piano.snap if s.pezzi[0].codice == "media~m1").mio is False
    assert next(s for s in piano.snap if len(s.pezzi) == 3).mio is True


def test_il_video_unito_ha_tutti_i_fotogrammi_senza_ricomprimere(piano, tmp_path):
    lungo = next(s for s in piano.snap if len(s.pezzi) == 3)
    nome = prepara.nome_di(lungo, set())
    assert prepara.prepara(lungo, tmp_path / nome, tmp_path / "l") == {"fatto": True, "rifatto": False}

    def letti(percorso):
        with av.open(str(percorso)) as dentro:
            return [(f.to_ndarray().tobytes(), float(f.time)) for f in dentro.decode(video=0)]

    intero = letti(tmp_path / nome)
    assert [q for q, _ in intero] == [q for p in lungo.pezzi for q, _ in letti(p.partenza)]
    tempi = [t for _, t in intero]
    assert len(intero) == 240 and all(0.05 < b - a < 0.16 for a, b in itertools.pairwise(tempi))
    with av.open(str(tmp_path / nome)) as dentro:
        assert sum(f.samples for f in dentro.decode(audio=0)) > 23 * 44100
    assert not list((tmp_path / "l").iterdir())


def test_la_scritta_torna_sul_video_e_sulla_foto(piano, tmp_path):
    for n, snap in enumerate(s for s in piano.snap if s.strati):
        arrivo = tmp_path / f"{n}{'.mp4' if snap.e_video else '.jpg'}"
        assert prepara.prepara(snap, arrivo, tmp_path / "l") == {"fatto": True, "rifatto": True}
        if snap.e_video:
            with av.open(str(arrivo)) as dentro:
                quadri = [numpy.asarray(f.to_image()).astype(int) for f in dentro.decode(video=0)]
            assert len(quadri) == 20
        else:
            quadri = [numpy.asarray(Image.open(arrivo)).astype(int)]
        for quadro in quadri:
            assert abs(quadro[84:96, 8:88] - numpy.array(ROSSO[:3])).mean() < 12
        originale = (numpy.asarray(Image.open(snap.pezzi[0].partenza)).astype(int)
                     if not snap.e_video else None)
        if originale is not None:
            assert abs(quadri[0][:70] - originale[:70]).mean() < 3


def test_una_scritta_di_un_altra_forma_non_si_mette_a_caso(piano, tmp_path):
    foto = next(s for s in piano.snap if s.strati and not s.e_video)
    storta = tmp_path / "s.png"
    storta.write_bytes(_strato(300, 100))
    strato = esportazione.Pezzo("s.png", "memories", T, 1, storta)
    snap = esportazione.Snap(foto.pezzi, {0: strato})
    assert prepara.prepara(snap, tmp_path / "a.jpg", tmp_path / "l") == {"fatto": False, "perche": "scritta"}
    assert not (tmp_path / "a.jpg").exists()


def test_gli_zip_danno_lo_stesso_risultato_della_cartella(esportati, piano, tmp_path):
    tutti = sorted(p for p in esportati.rglob("*") if p.is_file())
    import struct

    for n in (0, 1):
        with zipfile.ZipFile(tmp_path / f"{n}.zip", "w") as chiuso:
            for p in tutti[n::2]:
                info = zipfile.ZipInfo(str(p.relative_to(esportati)))
                info.extra = struct.pack("<HHBi", 0x5455, 5, 1, int(p.stat().st_mtime))
                chiuso.writestr(info, p.read_bytes())
    letto = prepara.progetta([tmp_path / "0.zip", tmp_path / "1.zip"])
    assert letto.conti() == piano.conti()
    assert [s.quando for s in letto.snap] == [s.quando for s in piano.snap]
    lungo = next(s for s in letto.snap if len(s.pezzi) == 2)
    assert prepara.prepara(lungo, tmp_path / "v.mp4", tmp_path / "l")["fatto"]


def test_dieci_pezzi_al_massimo():
    snap, visti = [], {}
    a_caso = numpy.random.default_rng(5)
    bordi = [a_caso.integers(0, 255, (64, 64)).astype(numpy.float32) for _ in range(15)]
    bordi = [b - b.mean() + 128 for b in bordi]
    for n in range(14):
        uno = esportazione.Snap([esportazione.Pezzo(f"{n}.mp4", "chat_media", T + n // 3, 1, None)])
        visti[id(uno)] = cuciture.Visto(10.0, (1, 1), True, bordi[n], bordi[n + 1])
        snap.append(uno)
    assert [len(s.pezzi) for s in cuciture.cuci(snap, visti)] == [10, 4]


def test_se_due_pezzi_vanno_bene_lo_stesso_non_si_sceglie_a_caso():
    bordo = numpy.random.default_rng(1).integers(0, 255, (64, 64)).astype(numpy.float32)
    altro = numpy.random.default_rng(2).integers(0, 255, (64, 64)).astype(numpy.float32)
    snap, visti = [], {}
    for n, (lungo, prima, ultima) in enumerate(((10, altro, bordo), (4, bordo, altro), (5, bordo, altro))):
        uno = esportazione.Snap([esportazione.Pezzo(f"{n}.mp4", "chat_media", T, 1, None)])
        visti[id(uno)] = cuciture.Visto(lungo, (1, 1), True, prima, ultima)
        snap.append(uno)
    fuori = cuciture.cuci(snap, visti)
    assert len(fuori) == 3 and all(s.dubbi == ["pezzi"] for s in fuori)


def test_la_data_nel_nome_vale_piu_di_quella_scritta_nel_video(piano, tmp_path):
    lungo = next(s for s in piano.snap if len(s.pezzi) == 2)
    arrivo = tmp_path / prepara.nome_di(lungo, set())
    prepara.prepara(lungo, arrivo, tmp_path / "l")
    with av.open(str(arrivo)) as dentro, av.open(
            str(tmp_path / f"x-{arrivo.name}"), "w", format="mp4") as fuori:
        fuori.metadata["creation_time"] = "2026-12-30T10:00:00Z"
        uscita = fuori.add_stream_from_template(dentro.streams.video[0])
        for p in dentro.demux(dentro.streams.video[0]):
            if p.dts is not None:
                p.stream = uscita
                fuori.mux(p)
    (tmp_path / f"x-{arrivo.name}").replace(arrivo)
    letti = metadati.leggi(arrivo)
    assert letti.data_locale.startswith("2023-11-1") and letti.origine_data == "snapchat"
    assert time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(lungo.quando)) == letti.istante_utc


def test_uno_snap_con_la_scritta_non_e_una_schermata(tmp_path):
    misura = next(iter(metadati.MISURE_SCHERMO))
    for nome, schermata in (("Snapchat-2023-11-14_22.13.20.png", False), ("altro.png", True)):
        Image.new("RGB", misura, (9, 90, 30)).save(tmp_path / nome)
        assert metadati.leggi(tmp_path / nome).sembra_schermata is schermata


@pytest.mark.parametrize(("prima", "cambia"), [
    ("file", True), ("nome", True), ("assente", True), ("exif", False), ("manuale", False),
    ("file_vista", False)])
def test_chi_c_e_gia_prende_la_data_di_snapchat_solo_se_era_indovinata(archivio_pieno, prima, cambia):
    with archivio_pieno.scrittura() as connessione:
        uno, due = (r[0] for r in connessione.execute("SELECT id FROM scatti ORDER BY id LIMIT 2"))
        connessione.execute("DELETE FROM segnalazioni")
        connessione.execute("UPDATE scatti SET origine_data = ?, data_locale = '2020-01-01T10:00:00', "
                            "giorno = '2020-01-01', sembra_schermata = 1", (prima,))
        connessione.executemany(
            "INSERT INTO snap (chiave, quando, video, durate, forma, pezzi, strati, anteprima, "
            "gia, gia_scatto) VALUES (?, ?, 0, '[]', 1, '[]', '{}', '', ?, ?)",
            [("a", T, "sicuro", uno), ("b", T, "forse", due)])
        assert scelta.rimetti_le_date(connessione) == int(cambia)
        righe = [tuple(connessione.execute(
            "SELECT origine_data, giorno, istante_utc, sembra_schermata FROM scatti WHERE id = ?",
            (q,)).fetchone()) for q in (uno, due)]
    if cambia:
        assert righe[0][0] == "snapchat" and righe[0][2] == "2023-11-14T22:13:20Z"
    else:
        assert righe[0][:2] == (prima, "2020-01-01")
    assert righe[0][3] == 0 and righe[1][:2] == (prima, "2020-01-01") and righe[1][3] == 1


def test_una_cartella_qualunque_viene_rifiutata(tmp_path):
    with pytest.raises(ErroreOfficina):
        esportazione.leggi([tmp_path])


def _ricompressa(immagine, qualita=60):
    scritto = io.BytesIO()
    immagine.resize((immagine.width * 3 // 2, immagine.height * 3 // 2)).save(scritto, "JPEG", quality=qualita)
    return Image.open(io.BytesIO(scritto.getvalue()))


def test_quelli_gia_caricati_a_mano_si_riconoscono(piano):
    lungo = next(s for s in piano.snap if len(s.pezzi) == 3)
    foto = next(s for s in piano.snap if s.strati and not s.e_video)
    viste = {id(s): gia_presenti.come_si_vede(s, s.pezzi[0].partenza) for s in piano.snap}
    dentro = gia_presenti.Archiviati([
        (1, "immagine", None, Image.fromarray(_scena(9)[:160, :96])),
        (2, "video", 24_300, _ricompressa(viste[id(lungo)])),
        (3, "immagine", None, _ricompressa(viste[id(foto)])),
        (4, "immagine", None, _ricompressa(viste[id(lungo)]))])
    trovato = dentro.cerca(viste[id(lungo)], 24.0, 3)
    assert (trovato.scatto_id, trovato.come) == (2, "sicuro")
    assert dentro.cerca(viste[id(lungo)], 60.0, 3).come == "forse"
    trovato = dentro.cerca(viste[id(foto)])
    assert (trovato.scatto_id, trovato.come) == (3, "sicuro")
    altro = next(s for s in piano.snap if len(s.pezzi) == 2)
    assert dentro.cerca(viste[id(altro)], 13.0, 2) is None
    assert gia_presenti.Archiviati([]).cerca(viste[id(foto)]) is None


def test_una_foto_quasi_tutta_nera_non_e_mai_sicura():
    nera = Image.new("L", (90, 160), 5)
    nera.paste(40, (10, 80, 60, 90))
    dentro = gia_presenti.Archiviati([(1, "immagine", None, nera)])
    assert dentro.cerca(nera).come == "forse"


def test_l_archivio_vero_si_legge_dalle_miniature(archivio_pieno):
    dentro = gia_presenti.leggi(archivio_pieno)
    quanti = archivio_pieno.connessione.execute(
        "SELECT COUNT(*) FROM file_media WHERE ruolo = 'principale'").fetchone()[0]
    assert len(dentro.scatti) == quanti > 5


def _pezzo(nome, quando, dove="chat_media", mio=True):
    pezzo = esportazione.Pezzo(nome, dove, quando, 10, None, mio=mio)
    pezzo.ruolo, pezzo.codice = esportazione._che_ruolo(nome, dove)
    return pezzo


class _Con(esportazione.Pezzo):
    def byte(self):
        return self.codice.encode()


def test_lo_stesso_snap_rimandato_con_la_scritta_non_e_una_copia():
    nudo, scritto = (esportazione.Snap([_pezzo("2023-11-14_a.jpg", T + n)]) for n in (0, 50))
    scritto.strati[0] = _Con("o.png", "chat_media", T + 50, 1, None, codice="ciao")
    tenuti, tolte = cuciture.senza_copie([nudo, scritto], {}, {id(nudo): "x", id(scritto): "x"})
    assert (len(tenuti), tolte) == (2, 0)


def test_una_cartella_che_ha_perso_le_date_si_ferma_e_lo_dice(esportati, tmp_path):
    copia = tmp_path / "copia"
    shutil.copytree(esportati, copia, copy_function=shutil.copyfile)
    with pytest.raises(ErroreOfficina) as detto:
        esportazione.leggi([copia])
    assert str(detto.value) == esportazione.DATE_PERSE


def test_un_ricordo_con_l_ora_sbagliata_prende_il_giorno_dal_nome(esportati, tmp_path):
    copia = tmp_path / "copia"
    shutil.copytree(esportati, copia)
    for ricordo in (copia / "memories").iterdir():
        os.utime(ricordo, (T + 10 ** 8, T + 10 ** 8))
    suo = next(p for p in esportazione.leggi([copia]) if p.nome.endswith("-main.jpg"))
    assert time.strftime("%Y-%m-%d", time.gmtime(suo.quando)) == "2023-11-14"


def test_senza_lo_zip_dei_messaggi_lo_chiede(esportati, tmp_path):
    copia = tmp_path / "copia"
    shutil.copytree(esportati, copia, ignore=shutil.ignore_patterns("*.json"))
    with pytest.raises(ErroreOfficina) as detto:
        esportazione.leggi([copia])
    assert str(detto.value) == esportazione.MANCA_UNO_ZIP


def test_si_riconosce_da_solo_e_gli_zip_vincono_sulla_cartella(esportati, tmp_path):
    assert esportazione.riconosci(esportati) == [esportati]
    assert esportazione.riconosci(esportati / "chat_media") == [esportati]
    assert esportazione.riconosci(esportati.parent) == [esportati]
    qui = tmp_path / "scaricati"
    shutil.copytree(esportati, qui / "export")
    with zipfile.ZipFile(qui / "uno.zip", "w") as chiuso:
        chiuso.write(esportati / "json/snap_history.json", "json/snap_history.json")
    with zipfile.ZipFile(qui / "altro.zip", "w") as chiuso:
        chiuso.writestr("vacanze/foto.jpg", b"x")
    assert esportazione.riconosci(qui) == [qui / "uno.zip"]
    assert esportazione.riconosci(qui / "altro.zip") == []
    assert esportazione.riconosci(tmp_path / "non_c_e") == []


def test_il_dubbio_dice_quali_due_pezzi_guardare(monkeypatch):
    uno, due = (esportazione.Snap([_pezzo(f"2023-11-14_{n}.mp4", T + n)]) for n in (0, 1))
    visto = cuciture.Visto(10.0, (1, 1, 0), True, None, None)
    monkeypatch.setattr(cuciture, "_continua", lambda a, b: 0.8)
    fatti = cuciture.cuci([uno, due], {id(uno): visto, id(due): visto})
    coppie = [(s.pezzi[0].nome, [d.pezzi[0].nome for d in s.forse_segue]) for s in fatti]
    assert ("2023-11-14_0.mp4", ["2023-11-14_1.mp4"]) in coppie
    assert all(s.dubbi == ["pezzi"] for s in fatti)


def test_non_sapere_di_chi_e_un_pezzo_non_impedisce_di_unirlo():
    a, b = _pezzo("2023-11-14_a.mp4", T, mio=None), _pezzo("2023-11-14_b.mp4", T + 1)
    assert esportazione.Snap([a, b]).mio is True
    assert esportazione.Snap([a]).mio is None


def test_foto_e_video_nello_stesso_secondo_non_diventano_una_live():
    from officina.importazione import abbinamento

    presi = set()
    nomi = [prepara.nome_di(esportazione.Snap([_pezzo(f"2023-11-14_x{t}", T)]), presi)
            for t in (".jpg", ".mp4")]
    assert nomi[0].rsplit(".", 1)[0] != nomi[1].rsplit(".", 1)[0]
    foto, video = (abbinamento.Candidato(n, nome, None, "2023-11-14T22:13:20", None, 3000, "c")
                   for n, nome in enumerate(nomi))
    assert abbinamento.confronta(video, foto).quanti == 0
    telefono = abbinamento.Candidato(9, "IMG_1.MOV", None, "2023-11-14T22:13:20", None, 3000, "c")
    assert not abbinamento.cerca_gemella(telefono, [foto]).da_chiedere


def _paesaggio(spostato=0):
    grande = Image.fromarray(_scena(5)).resize((3200, 480))
    return grande.crop((200 + spostato, 0, 200 + spostato + 270, 480))


def test_due_scatti_quasi_uguali_non_sono_mai_sicuri():
    dentro = gia_presenti.Archiviati([(1, "immagine", None, _ricompressa(_paesaggio(), 60))])
    assert dentro.cerca(_paesaggio()).come == "sicuro"
    mosso = dentro.cerca(_paesaggio(9))
    assert mosso is None or mosso.come == "forse"
    scritto = _paesaggio()
    scritto.paste((20, 20, 20), (0, 230, 270, 270))
    assert dentro.cerca(scritto).come == "forse"


def test_uno_scatto_dell_archivio_vale_per_uno_snap_solo():
    uno, due = (gia_presenti.Riscontro(7, q, "sicuro") for q in (0.99, 0.999))
    fatti = gia_presenti.uno_a_uno({1: uno, 2: due})
    assert (fatti[1].come, fatti[2].come) == ("forse", "sicuro")
