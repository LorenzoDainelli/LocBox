from __future__ import annotations

import pytest

from officina.importazione.motore import Motore
from officina.ritocco import coda, tagli
from prove.test_barra_alta_nel_browser import accendi
from prove.test_luoghi_nel_browser import apri
from prove.test_ritocco_pagina import (
    _in_coda,
    _pronto,
    _un_altro,
    cartella,
    cliente,
    importato,
    turno_pulito,
)
from prove.test_taglio_nel_browser import _con
from prove.test_unione_nel_browser import tre_video

sync_api = pytest.importorskip("playwright.sync_api")
__all__ = ["cartella", "cliente", "importato", "tre_video", "turno_pulito"]


@pytest.fixture
def nuova(monkeypatch):
    yield from accendi(monkeypatch, "_navigazione.html", "ritocco.html", "ritocco-tagli.html",
                       "ritocco-rivedi.html")


def test_i_lavori_si_scelgono_e_si_aprono(request, nuova):
    archivio = request.getfixturevalue("importato")
    cartella_ = request.getfixturevalue("cartella")
    pronto = _pronto(archivio)
    _un_altro(cartella_ / "2018" / "giro.mp4", cartella_ / "2018" / "altro.mp4")
    motore = Motore(archivio)
    motore.prepara([cartella_])
    motore.esegui()
    in_coda = _in_coda(archivio, "altro.mp4")
    giro, browser, pagina, errori = apri(archivio, 1440, 810)
    try:
        pagina.goto("http://prova/ritocco")
        pagina.wait_for_load_state("networkidle")
        assert pagina.locator("[data-mo-carta]").count() == 2
        assert pagina.locator(f"[data-mo-detto='{pronto}']").is_visible()
        pagina.keyboard.press("ArrowRight")
        detto = pagina.locator(f"[data-mo-detto='{in_coda}']")
        assert detto.is_visible() and "In attesa" in detto.inner_text()
        detto.get_by_role("button", name="Togli dalla fila").click()
        sync_api.expect(pagina.locator("[data-mo-carta]")).to_have_count(1)
        pagina.locator("[data-mo-carta]").click()
        pagina.wait_for_url(f"**/ritocco/rivedi?lavoro={pronto}")
        pagina.wait_for_load_state("networkidle")
    finally:
        browser.close()
        giro.stop()
    assert not errori


def test_senza_lavori_lo_dice(request, nuova):
    risposta = request.getfixturevalue("cliente").get("/ritocco")
    assert "Nessun lavoro." in risposta.text


def test_i_fatti_si_filtrano_e_si_uniscono(request, nuova):
    archivio = request.getfixturevalue("archivio")
    _, fatti, _ = request.getfixturevalue("tre_video")
    giro, browser, pagina, errori = apri(archivio, 1440, 810)
    try:
        pagina.goto("http://prova/ritocco/tagli")
        pagina.wait_for_load_state("networkidle")
        assert pagina.locator(".mo-te:visible").count() == 6
        pagina.locator("[data-mo-filtro=coperti]").click()
        assert pagina.locator("[data-mo-vuoto]").is_visible()
        pagina.locator("[data-mo-filtro=tagli]").click()
        assert pagina.locator(".mo-te:visible").count() == 6
        primo, secondo = fatti["IMG_0001.MP4"][0], fatti["IMG_0002.MP4"][1]
        molo = pagina.locator(".mo-molo")
        assert not molo.is_visible()
        pagina.locator(f".tt-mattonella[data-scatto='{primo}']").click()
        sync_api.expect(pagina.locator(".tt-mattonella.non-va")).to_have_count(2)
        assert "misure diverse" in pagina.locator(".mo-te:has(.non-va) small").first.inner_text()
        pagina.locator(f".mo-im[href='/scatto/{secondo}']").click()
        assert "2 tagli" in pagina.locator("#tt-presi").inner_text()
        pagina.locator("#tt-lascia").click()
        sync_api.expect(molo).not_to_be_visible()
        assert not pagina.locator(".non-va").count()
        pagina.locator(f".tt-mattonella[data-scatto='{primo}']").click()
        pagina.locator(f".tt-mattonella[data-scatto='{secondo}']").click()
        pagina.locator("#tt-unisci").click()
        pagina.wait_for_url("**/scatto/*")
    finally:
        browser.close()
        giro.stop()
    assert not errori


def test_i_coperti_hanno_scatto_e_giorno(request):
    archivio = request.getfixturevalue("importato")
    lavoro_id = _pronto(archivio)
    with archivio.lettura() as connessione:
        assert tagli.coperti(connessione) == []
    with archivio.scrittura() as connessione:
        connessione.execute("UPDATE ritocchi SET stato = 'fatto', fatto_il = '2026-01-02T10:00:00Z' "
                            "WHERE lavoro_id = ?", (lavoro_id,))
        lavoro = coda.per_id(connessione, lavoro_id)
        [uno] = tagli.coperti(connessione)
    assert uno["scatto"] == lavoro["scatto_id"] and uno["genere"] == "video"
    assert uno["giorno"] and uno["durata"] and uno["proporzione"] > 0


def test_l_editor_nuovo_taglia_e_cambia_segno(archivio, tmp_path, monkeypatch):
    accese = accendi(monkeypatch, "_navigazione.html", "taglio.html")
    next(accese)
    _, scatto, _ = _con(archivio, tmp_path, monkeypatch)
    giro, browser, pagina, errori = apri(archivio, 1440, 810)
    try:
        pagina.goto(f"http://prova/taglio/{scatto}")
        sync_api.expect(pagina.locator("#tg-inizio")).to_be_enabled()
        pagina.locator(".tg-fotogrammi img").first.wait_for()
        assert pagina.locator("[data-segno=suona]").is_visible()
        pagina.locator("#tg-gira").click()
        sync_api.expect(pagina.locator("[data-segno=pausa]")).to_be_visible()
        pagina.locator("#tg-gira").click()
        for tasto in ("i", "ArrowRight", "ArrowRight", "o"):
            pagina.keyboard.press(tasto)
        assert pagina.locator(".tg-pz").count() == 1
        assert pagina.locator("#tg-apri-salva").is_enabled()
    finally:
        browser.close()
        giro.stop()
        next(accese, None)
    assert not errori
