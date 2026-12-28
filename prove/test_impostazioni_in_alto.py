from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from officina.errori import ErroreOfficina
from prove.test_barra_alta_nel_browser import accendi
from prove.test_luoghi_nel_browser import apri

sync_api = pytest.importorskip("playwright.sync_api")
TRE = "#5FB3E6,#7CC4F0,#1F5F85"


@pytest.fixture(autouse=True)
def aspetto_di_partenza():
    from officina.programma import carta

    def pulisci():
        tutta = carta.leggi()
        tutta.pop("aspetto", None)
        carta.scrivi(tutta)

    pulisci()
    yield
    pulisci()


@pytest.fixture
def nuova(monkeypatch):
    yield from accendi(monkeypatch, "_navigazione.html", "impostazioni.html", "intelligenza.html")


@pytest.fixture
def pagina(archivio_pieno, nuova):
    giro, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    yield pagina
    browser.close()
    giro.stop()
    assert not errori


def test_la_tinta_si_salva_si_toglie_e_non_accetta_altro():
    from officina.programma import aspetto

    aspetto.imposta("accento", "bianco")
    assert aspetto.imposta("tinta", TRE)["tinta"] == TRE
    scelte = aspetto.leggi()
    assert scelte["accento"] == "arancio"
    assert aspetto.attributi_html(scelte).endswith(
        'data-accento="tinta" style="--tinta-chiara:#5FB3E6;--tinta-scura:#7CC4F0;--tinta-scritta:#1F5F85"')
    assert "7CC4F0" in aspetto.colori_per_l_aggiornamento({**scelte, "tema": "scuro"}, False)
    assert "5FB3E6" in aspetto.colori_per_l_aggiornamento({**scelte, "tema": "chiaro"}, False)
    for storta in ("", "rosso", "#fff", TRE + '"', TRE.lower(), TRE + "\n"):
        with pytest.raises(ErroreOfficina):
            aspetto.imposta("tinta", storta)
    assert "tinta" not in aspetto.imposta("tinta", "nessuna")


def test_la_strada_dei_modelli(archivio):
    from officina.web.server import app

    risposta = TestClient(app, client=("127.0.0.1", 51000)).get("/impostazioni/modelli")
    assert risposta.status_code == 200
    assert "/modelli/scarica-quel-che-manca" in risposta.text


def test_ogni_parte_si_apre_e_i_vecchi_indirizzi_portano_nel_posto_giusto(pagina):
    pagina.goto("http://prova/impostazioni")
    parti = pagina.locator("[data-im-vai]")
    for i in range(parti.count()):
        parti.nth(i).click()
        aperte = pagina.locator("[data-im-s]:visible")
        assert aperte.count() == 1
        assert aperte.get_attribute("id") == parti.nth(i).get_attribute("data-im-vai")
    for vecchio, nuovo in (("c5", "copie-e-dati"), ("c6", "sicurezza"), ("salute", "programma"), ("da-scaricare", "foto-e-video"), ("tasti", "tasti")):
        pagina.evaluate("dove => { location.hash = dove; }", vecchio)
        pagina.locator(f"#{nuovo}").wait_for()
    pagina.evaluate("location.hash = 'salute'")
    pagina.locator("#pagina-stato").wait_for()


def test_la_ricerca_trova_in_tutte_le_parti(pagina):
    pagina.goto("http://prova/impostazioni")
    casella = pagina.locator("#apri-lente .cerca-frase")
    casella.fill("backup")
    assert pagina.locator("[data-im-r]:visible").count() == 2
    casella.fill("zzzz")
    assert pagina.locator("#imp-niente").is_visible()
    casella.press("Escape")
    assert pagina.locator("#aspetto").is_visible() and not pagina.locator("#imp-niente").is_visible()


def test_le_scelte_si_salvano(archivio_pieno, pagina):
    pagina.goto("http://prova/impostazioni#foto-e-video")
    pagina.locator('[data-chiave="miglioria_misura"][data-valore="fhd"]').click()
    pagina.get_by_text("1920 × 1080").first.wait_for()
    pagina.locator('.commuta[data-chiave="miglioria_120"]').click()
    assert pagina.locator('[data-im-serve="miglioria_120"] .im-fila').get_attribute("inert") is not None
    pagina.wait_for_load_state("networkidle")
    assert archivio_pieno.impostazione("miglioria_misura") == "fhd"
    assert archivio_pieno.impostazione("miglioria_120") is False
    pagina.goto("http://prova/impostazioni#aspetto")
    pagina.locator('[data-im-vista="albero.vista"] [data-valore="rami"]').click()
    pagina.locator('[data-im-vista="etichetta.scrivi"] [data-valore="false"]').click()
    assert pagina.evaluate("[localStorage['albero.vista'], localStorage['etichetta.scrivi']]") == ["rami", "false"]
    pagina.reload()
    assert pagina.locator('[data-im-vista="albero.vista"] .piena').inner_text() == "Rami"


def test_il_colore_cambia_tutta_la_pagina_e_resta(pagina):
    from officina.programma import aspetto

    pagina.goto("http://prova/impostazioni")
    accento = "getComputedStyle(document.querySelector('.im-quadro .im-punto')).backgroundColor"
    prima = pagina.evaluate(accento)
    pagina.locator('.im-tinte [aria-label="Cielo"]').click()
    pagina.wait_for_timeout(700)
    assert pagina.evaluate(accento) != prima
    assert aspetto.leggi()["tinta"].split(",")[1] == pagina.locator('[data-im-codice="hex"]').input_value()
    pagina.reload()
    assert pagina.locator('.im-tinte [aria-label="Cielo"]').get_attribute("aria-pressed") == "true"
    pagina.locator('[data-im-codice="hex"]').fill("#FF0000")
    assert "Hai scritto #FF0000" in pagina.locator("[data-im-detto]").inner_text()
    quadro = pagina.locator(".im-quadro").bounding_box()
    pagina.mouse.move(quadro["x"] + 40, quadro["y"] + 40)
    pagina.mouse.down()
    pagina.mouse.move(quadro["x"] + 300, quadro["y"] + 90, steps=5)
    pagina.mouse.up()
    pagina.wait_for_timeout(700)
    trascinato = aspetto.leggi()["tinta"]
    pagina.locator('.im-tinte [aria-label="Pesca"]').click()
    pagina.wait_for_timeout(700)
    assert trascinato and "tinta" not in aspetto.leggi()
    assert pagina.evaluate(accento) == prima


def test_la_tastiera_mostra_chi_usa_un_tasto(pagina):
    pagina.goto("http://prova/impostazioni#tasti")
    tutti = pagina.locator(".tk-riga").count()
    pagina.locator(".im-tastiera button", has_text="/").click()
    assert pagina.locator(".tk-riga").count() == 1 < tutti
    pagina.get_by_text("Mostra tutti").click()
    assert pagina.locator(".tk-riga").count() == tutti
    pagina.locator("[data-tasti-zona]").select_option("etichetta")
    assert pagina.locator(".tk-riga").count() > tutti


def test_le_due_ricerche_lente_stanno_in_intelligenza(archivio_pieno, pagina):
    pagina.goto("http://prova/intelligenza")
    pagina.locator('[data-lavoro="volti"] h2').click()
    with pagina.expect_response(lambda risposta: risposta.request.method == "POST"):
        pagina.locator('[data-in-lente="volti_piccoli"]').click()
    assert archivio_pieno.impostazione("volti_piccoli") is True
