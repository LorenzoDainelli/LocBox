from __future__ import annotations

import shutil
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from prove.test_barra_alta_nel_browser import accendi
from prove.test_luoghi_nel_browser import apri
from prove.test_snap_sistemati import _ricompressa, esportati  # noqa: F401

sync_api = pytest.importorskip("playwright.sync_api")
aspetta = sync_api.expect


@pytest.fixture
def nuova(monkeypatch):
    yield from accendi(monkeypatch, "_navigazione.html", "importazione.html", "_ag_importazione.html")


@pytest.fixture
def preparati(archivio_pieno, esportati, tmp_path):  # noqa: F811
    from officina.importazione.motore import Motore
    from officina.web import snap
    from officina.web.server import app

    a_mano = tmp_path / "a mano"
    a_mano.mkdir()
    with Image.open(next((esportati / "chat_media").glob("*.jpg"))) as foto:
        _ricompressa(foto, 88).save(a_mano / "scaricata.jpg")
    motore = Motore(archivio_pieno)
    motore.prepara([a_mano])
    motore.esegui()
    cliente = TestClient(app, client=("127.0.0.1", 51000))
    detto = cliente.post("/importazione/cartella", data={"percorso": str(esportati)},
                         follow_redirects=False)
    assert (detto.status_code, detto.headers["location"]) == (303, "/snap")
    snap.lavoro.aspetta_che_finisca(40)
    assert snap.lavoro.guasto == "", snap.lavoro.dettaglio
    yield cliente
    snap.ferma(5)


def _righe(archivio, domanda):
    with archivio.lettura() as connessione:
        return [tuple(r) for r in connessione.execute(domanda)]


def _fino_a(vero, secondi=20):
    fine = time.monotonic() + secondi
    while not vero():
        assert time.monotonic() < fine
        time.sleep(0.1)


def test_dal_primo_sguardo_alla_galleria(archivio_pieno, preparati, nuova, tmp_path, monkeypatch):
    arrivo = tmp_path / "tenuti"
    preparati.post("/api/snap/arrivo", data={"percorso": str(arrivo)})
    lungo, corto = (r[0] for r in _righe(
        archivio_pieno, "SELECT id FROM snap WHERE video = 1 AND strati = '{}' ORDER BY quando"))
    with archivio_pieno.scrittura() as connessione:
        connessione.execute("INSERT INTO snap_coppie (prima, dopo) VALUES (?, ?)", (lungo, corto))
    giro, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        pagina.goto("http://prova/snap")
        aspetta(pagina.locator(".sn-uno")).to_be_visible()

        def conto(quale):
            return pagina.locator(f'.ba [data-k="{quale}"] small')

        aspetta(conto("tutti")).to_have_text("2")
        aspetta(conto("dubbi")).to_have_text("1")
        aspetta(conto("gia")).to_have_text("1")
        aggiungi = pagina.locator("#sn-aggiungi")
        aspetta(aggiungi).to_be_disabled()

        pagina.keyboard.press("ArrowUp")
        aspetta(aggiungi).to_have_text("Aggiungi 1 scatto")
        pagina.keyboard.press("ArrowDown")
        aspetta(conto("no")).to_have_text("1")
        aspetta(pagina.locator(".sn-vuoto h2")).to_have_text("Qui hai finito")
        pagina.keyboard.press("Control+z")
        aspetta(conto("tutti")).to_have_text("1")
        pagina.locator("[data-sn=scritta]").click()
        pagina.wait_for_timeout(400)
        pagina.keyboard.press("ArrowUp")
        aspetta(aggiungi).to_have_text("Aggiungi 2 scatti")

        pagina.locator(".ba [data-k=dubbi]").click()
        aspetta(pagina.locator(".sn-dati h2")).to_have_text("È un video solo?")
        pagina.locator("[data-sn=risposta][data-k=si]").click()
        aspetta(conto("tutti")).to_have_text("1")
        pagina.locator(".ba [data-k=tutti]").click()
        aspetta(pagina.locator(".sn-filo b")).to_have_count(4)
        pagina.keyboard.press("ArrowUp")
        aspetta(aggiungi).to_have_text("Aggiungi 3 scatti")

        pagina.reload()
        aspetta(aggiungi).to_have_text("Aggiungi 3 scatti")
        aggiungi.click()
        aspetta(pagina.locator("#sn-arrivo")).to_have_value(str(arrivo))
        pagina.locator("#sn-dove [type=submit]").click()
        aspetta(pagina.locator(".sn-vuoto h2")).to_have_text("3 scatti tenuti", timeout=30_000)
    finally:
        browser.close()
        giro.stop()
    assert not errori

    from officina.web.strade import comune

    _fino_a(lambda: not comune.lavoro.sta_lavorando)
    dentro = _righe(archivio_pieno, "SELECT p.percorso, s.data_locale, s.genere FROM percorsi p "
                                    "JOIN file_media f ON f.id = p.file_id JOIN scatti s ON s.id = f.scatto_id "
                                    "JOIN cartelle_sorgente c ON c.id = p.cartella_id "
                                    "JOIN gruppi g ON g.id = c.gruppo_id WHERE g.nome = 'Snapchat'")
    assert len(dentro) == 3
    assert {r[2] for r in dentro} == {"video", "foto"}
    for percorso, quando, _ in dentro:
        assert quando[:10] in percorso
        assert quando[11:19].replace(":", ".") in percorso
    assert not list(arrivo.glob("~*"))
    assert _righe(archivio_pieno, "SELECT count(*) FROM snap WHERE importato_il IS NULL AND qui = 1") == [(1,)]


def test_rimettere_gli_stessi_zip_non_ripropone_quello_che_hai_deciso(archivio_pieno, preparati, esportati):  # noqa: F811
    from officina.web import snap

    elenco = preparati.get("/api/snap/elenco").json()["snap"]
    gia = next(x for x in elenco if x["gia"] == "sicuro")
    altro = next(x for x in elenco if x["gia"] is None)
    assert gia["gia_file"]
    preparati.post("/api/snap/scelte", json={"snap": [{"id": altro["id"], "scelta": "no"}]})
    preparati.post("/snap/prepara", data={"percorso": str(esportati)}, follow_redirects=False)
    snap.lavoro.aspetta_che_finisca(40)
    dopo = {x["id"]: x for x in preparati.get("/api/snap/elenco").json()["snap"]}
    assert dopo.keys() == {x["id"] for x in elenco}
    assert dopo[altro["id"]]["scelta"] == "no"


def test_le_scelte_sbagliate_non_cambiano_niente(archivio_pieno, preparati):
    elenco = preparati.get("/api/snap/elenco").json()
    uno = elenco["snap"][0]["id"]
    for corpo in ({"snap": [{"id": uno, "scelta": "forse"}]}, {"snap": [{"id": 99_999, "scelta": "si"}]},
                  {"snap": [{"scelta": "si"}]}, {"coppie": [{"prima": uno, "dopo": uno, "risposta": "si"}]}):
        assert preparati.post("/api/snap/scelte", json=corpo).status_code >= 400
    assert preparati.get("/api/snap/elenco").json() == elenco


def test_il_video_unito_si_guarda_anche_a_pezzi_e_senza_i_file_lo_dice(archivio_pieno, preparati, esportati):  # noqa: F811
    lungo = next(x for x in preparati.get("/api/snap/elenco").json()["snap"] if len(x["durate"]) == 3)
    intero = preparati.get(f"/snap/{lungo['id']}/guarda")
    assert intero.headers["content-type"] == "video/mp4"
    parte = preparati.get(f"/snap/{lungo['id']}/guarda", headers={"Range": "bytes=10-19"})
    assert (parte.status_code, parte.content) == (206, intero.content[10:20])
    assert preparati.get(f"/snap/{lungo['id']}/guarda", headers={"Range": "bytes=999999999-"}).status_code == 416
    chat = esportati / "chat_media"
    chat.rename(esportati / "via")
    try:
        from officina.web import snap

        snap._uniti.clear()
        detto = preparati.get(f"/snap/{lungo['id']}/guarda", headers={"Accept": "application/json"})
        assert detto.status_code >= 400
        assert detto.json()["messaggio"] == snap.NON_CI_SONO
        assert preparati.get(f"/snap/{lungo['id']}/anteprima").status_code == 200
    finally:
        (esportati / "via").rename(chat)


def test_una_cartella_sbagliata_non_fa_perdere_le_scelte(archivio_pieno, preparati, esportati, tmp_path):  # noqa: F811
    from officina.snap import esportazione
    from officina.web import snap

    elenco = preparati.get("/api/snap/elenco").json()
    rovinata = tmp_path / "rovinata"
    shutil.copytree(esportati, rovinata, copy_function=shutil.copyfile)
    preparati.post("/snap/prepara", data={"percorso": str(rovinata)}, follow_redirects=False)
    snap.lavoro.aspetta_che_finisca(40)
    come = preparati.get("/api/snap").json()
    assert (come["guasto"], come["stato"]) == (esportazione.DATE_PERSE, "scelta")
    assert preparati.get("/api/snap/elenco").json() == elenco


def _video(cliente):
    return [x for x in cliente.get("/api/snap/elenco").json()["snap"] if x["video"]]


def _codici(archivio, quale):
    from officina.snap import scelta

    with archivio.lettura() as connessione:
        return [p.nome[13] for p in scelta.intero(connessione, quale).snap.pezzi]


def test_un_video_si_divide_e_resta_diviso_anche_rileggendo_gli_zip(archivio_pieno, preparati, esportati):  # noqa: F811
    from officina.web import snap

    lungo, corto = (x["id"] for x in _video(preparati) if len(x["durate"]) > 1)
    assert _codici(archivio_pieno, lungo) == ["c", "a", "b"]
    intero = preparati.get(f"/snap/{lungo}/guarda").content
    suoi = preparati.post(f"/api/snap/{lungo}/pezzi").json()["pezzi"]
    assert suoi[0] == lungo and len(suoi) == 3
    assert _codici(archivio_pieno, lungo) == ["c", "a", "b"]
    assert preparati.get(f"/snap/{lungo}/guarda").content == intero
    assert preparati.post(f"/api/snap/{lungo}/pezzi").json()["pezzi"] == [lungo]
    taglio = {"prima": suoi[1], "dopo": suoi[2], "risposta": "no"}
    assert preparati.post("/api/snap/scelte", json={"coppie": [taglio]}).status_code == 200
    assert _codici(archivio_pieno, lungo) == ["c", "a"]
    assert _codici(archivio_pieno, suoi[2]) == ["b"]
    assert all(preparati.get(f"/snap/{q}/anteprima").status_code == 200 for q in suoi)
    prima = preparati.get("/api/snap/elenco").json()
    preparati.post("/snap/prepara", data={"percorso": str(esportati)}, follow_redirects=False)
    snap.lavoro.aspetta_che_finisca(40)
    assert snap.lavoro.guasto == ""
    assert preparati.get("/api/snap/elenco").json() == prima
    unito = {"prima": suoi[2], "dopo": corto, "risposta": "si"}
    assert preparati.post("/api/snap/scelte", json={"coppie": [unito]}).status_code == 200
    assert _codici(archivio_pieno, suoi[2]) == ["b", "e", "d"]
    for sbagliata in ({"prima": lungo, "dopo": corto, "risposta": "si"},
                      {"prima": corto, "dopo": suoi[2], "risposta": "si"}):
        assert preparati.post("/api/snap/scelte", json={"coppie": [sbagliata]}).status_code >= 400
    assert _codici(archivio_pieno, lungo) == ["c", "a"]


def test_due_video_registrati_in_modo_diverso_non_si_uniscono(archivio_pieno, preparati, monkeypatch):
    from officina.snap import cuciture
    from officina.web import snap

    lungo, corto = (x["id"] for x in _video(preparati) if len(x["durate"]) > 1)
    monkeypatch.setattr(cuciture, "si_attaccano", lambda quali: False)
    detto = preparati.post("/api/snap/scelte", headers={"Accept": "application/json"},
                           json={"coppie": [{"prima": lungo, "dopo": corto, "risposta": "si"}]})
    assert detto.status_code >= 400 and detto.json()["messaggio"] == snap.NON_SI_UNISCONO
    assert _codici(archivio_pieno, lungo) == ["c", "a", "b"]


def test_dividi_e_unisci_dalla_pagina(archivio_pieno, preparati, nuova):
    giro, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        pagina.goto("http://prova/snap")
        pezzi = pagina.locator(".sn-dati")
        conto = pagina.locator('.ba [data-k="tutti"] small')
        aspetta(pezzi).to_contain_text("3 pezzi uniti in un video")
        prima = int(conto.inner_text())
        dividi, unisci = pagina.locator("[data-sn=dividi]"), pagina.locator("[data-sn=unisci]")
        aspetta(dividi).to_contain_text("Dividi dopo il pezzo")
        filo = pagina.locator(".sn-filo")
        video = pagina.locator(".sn-vetro video")
        _fino_a(lambda: video.evaluate("v => v.readyState > 1"))
        gioca = pagina.locator("[data-sn=gioca]")
        for quale in ("gioca", "pausa", "gioca", "pausa"):
            gioca.click()
            aspetta(gioca.locator(f'svg[data-icona="{quale}"]')).to_have_count(1)
        filo.click(position={"x": filo.bounding_box()["width"] * 0.8, "y": 10})
        aspetta(dividi).to_have_text("Dividi dopo il pezzo 2")
        pagina.screenshot(path="/dev/shm/dividi.png")
        dividi.click()
        aspetta(pagina.locator("#sn-dice span")).to_have_text("Ora sono due video.")
        aspetta(pezzi).to_contain_text("2 pezzi uniti in un video")
        aspetta(conto).to_have_text(str(prima + 1))
        aspetta(dividi).to_have_text("Dividi in due")
        pagina.keyboard.press("Control+z")
        aspetta(pezzi).to_contain_text("3 pezzi uniti in un video")
        aspetta(conto).to_have_text(str(prima))
        unisci.click()
        aspetta(pezzi).to_contain_text("5 pezzi uniti in un video")
        aspetta(conto).to_have_text(str(prima - 1))
        _fino_a(lambda: video.evaluate("v => v.duration > 36"))
        pagina.reload()
        aspetta(pezzi).to_contain_text("5 pezzi uniti in un video")
    finally:
        browser.close()
        giro.stop()
    assert not errori
