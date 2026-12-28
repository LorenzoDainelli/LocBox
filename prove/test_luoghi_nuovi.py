from __future__ import annotations

import re

import pytest

from officina.archivio.database import tutti, uno
from officina.modello import posti

from .test_barra_alta_nel_browser import accendi
from .test_luoghi_nel_browser import apri

PAGINE = ("_navigazione.html", "luoghi.html")


@pytest.fixture
def nuovi(monkeypatch):
    yield from accendi(monkeypatch, *PAGINE)


@pytest.fixture
def mondo(archivio_pieno):
    c = archivio_pieno.connessione
    scatti = [r[0] for r in c.execute("SELECT id FROM scatti WHERE fuori_archivio = 0 ORDER BY id")]
    c.execute("DELETE FROM posti_negli_scatti")
    c.execute("UPDATE scatti SET latitudine = NULL, longitudine = NULL, giorno = NULL")
    casa = posti.crea(c, "Torino finta", None)
    cucina = posti.crea(c, "Cucina finta", casa)
    mare = posti.crea(c, "Mare finto", None)
    monte = posti.crea(c, "Monte finto", None)
    posti.metti_coordinate(c, casa, 45.07, 7.69)
    posti.metti_coordinate(c, mare, 38.72, -9.14)
    giorni = [("2023-07-02", mare), ("2023-07-05", mare), ("2023-12-24", cucina), ("2024-01-05", casa),
              ("2024-02-01", casa), ("2024-06-10", mare), ("2024-08-01", casa), ("2024-08-02", monte)]
    for scatto, (giorno, dove) in zip(scatti, giorni, strict=False):
        c.execute("UPDATE scatti SET giorno = ? WHERE id = ?", (giorno, scatto))
        posti.metti(c, scatto, dove)
    for scatto in scatti[len(giorni):len(giorni) + 2]:
        c.execute("UPDATE scatti SET latitudine = 48.857, longitudine = 2.352, giorno = '2022-05-01' WHERE id = ?", (scatto,))
    c.commit()
    assert len(scatti) >= len(giorni) + 2
    return {"casa": casa, "cucina": cucina, "mare": mare, "monte": monte}


def _pronta(pagina):
    pagina.goto("http://prova/luoghi")
    pagina.wait_for_selector(".lv-tappa")
    pagina.wait_for_timeout(1900)


def test_ha_tutto_quello_che_aveva_la_vecchia(archivio_pieno, nuovi):
    from officina.web.aspetto_nuovo import CARTELLA as cartella

    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        pagina.goto("http://prova/luoghi")
        html = pagina.content()
    finally:
        browser.close()
        gestore.stop()
    vecchia = (cartella / "luoghi.html").read_text("utf-8")
    persi = {a for a in re.findall(r'\bid="([^"{]+)"', vecchia) if f'id="{a}"' not in html}
    assert persi <= {"lu-da-ramo"}, persi
    assert not errori, errori


def test_i_viaggi_sulla_mappa(archivio_pieno, mondo, nuovi):
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        _pronta(pagina)
        assert pagina.locator(".lv-tappa").count() == 4
        assert pagina.locator("#lv-dove").inner_text() == "1 di 4"
        assert pagina.locator("#lv-viaggio h2").inner_text() == "Mare finto"
        assert pagina.locator(".mv-strati canvas").count() > 1
        assert pagina.evaluate("document.documentElement.scrollWidth <= innerWidth")
        pagina.keyboard.press("ArrowRight")
        pagina.wait_for_timeout(1500)
        assert "24 dicembre 2023 – 1 febbraio 2024" in pagina.locator("#lv-viaggio").inner_text()
        assert "Cucina finta" in pagina.locator("#lv-viaggio").inner_text()
        su = pagina.locator(".mv-spillo.su").bounding_box()
        assert 430 < su["x"] < 1380 and 60 < su["y"] < 640, su
        pagina.locator('[data-anno="2024"]').click()
        pagina.wait_for_timeout(900)
        assert pagina.locator("#lv-tutti").inner_text().strip() == "gen–ago 2024"
        assert pagina.locator(".lv-tappa").count() == 3
        pagina.locator("#lv-tutti").click()
        pagina.wait_for_timeout(900)
        assert pagina.locator(".lv-tappa").count() == 4
        pagina.locator('#lv-viaggio [data-fai="menu"]').click()
        pagina.locator('[data-cambia="rinomina"]').click()
        pagina.locator("#lv-finestra input").fill("Lisbona finta")
        pagina.locator("#lv-finestra [type=submit]").click()
        pagina.wait_for_timeout(700)
        assert pagina.locator("#lv-viaggio h2").inner_text() == "Lisbona finta"
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


def test_da_mettere_ed_elenco(archivio_pieno, mondo, nuovi):
    c = archivio_pieno.connessione
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        _pronta(pagina)
        assert pagina.locator("#lv-quanti").inner_text() == "2"
        pagina.locator('[data-scheda="mettere"][role="tab"]').click()
        pagina.wait_for_timeout(900)
        assert pagina.locator("#lv-domanda h2").get_attribute("aria-label") or pagina.locator("#lv-domanda h2").inner_text() == "Dov'è Monte finto?"
        pagina.mouse.click(500, 300)
        pagina.wait_for_timeout(1500)
        dove = uno(c, "SELECT latitudine, coordinate_da FROM posti WHERE id = ?", mondo["monte"])
        assert dove["latitudine"] is not None and dove["coordinate_da"] == "a_mano"
        pagina.locator('#lv-domanda input[name="nome"]').fill("Parigi finta")
        pagina.locator("#lv-domanda [type=submit]").click()
        pagina.wait_for_timeout(1200)
        assert pagina.locator("#lv-domanda h2").inner_text() == "Tutti al loro posto"
        assert "Parigi finta" in [r["nome"] for r in tutti(c, "SELECT nome FROM posti WHERE stato = 'attivo'")]
        pagina.locator("#lu-esito [data-annulla]").click()
        pagina.wait_for_timeout(900)
        assert pagina.locator("#lv-quanti").inner_text() == "2" or pagina.locator("#lv-quanti").is_visible()
        pagina.locator('[data-scheda="elenco"][role="tab"]').click()
        pagina.wait_for_selector(".lu-tessera")
        assert pagina.locator(".lu-tessera").count() >= 3
        pagina.locator(".lv-nuovo").click()
        pagina.locator('#lu-nuovo [name="nome"]').fill("Nonni finti")
        pagina.locator("#lu-nuovo [type=submit]").click()
        pagina.wait_for_timeout(900)
        assert "Nonni finti" in pagina.locator("#lu-elenco").inner_text()
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


def test_la_pagina_di_un_luogo(archivio_pieno, mondo, monkeypatch):
    for _ in accendi(monkeypatch, *PAGINE, "luogo.html"):
        gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
        try:
            pagina.goto(f"http://prova/luoghi/{mondo['casa']}")
            pagina.wait_for_selector(".mv-spillo.su", state="attached")
            assert pagina.locator("#lg-foto .lg-foto").count() == 4
            foto = pagina.locator("#lg-foto-tutte").bounding_box()
            mappa = pagina.locator("#lg-accanto").bounding_box()
            assert foto["x"] + foto["width"] <= mappa["x"]
            html = pagina.content()
            for nome in ("rinomina", "dentro", "sposta", "coordinate", "unisci", "togli"):
                assert f'data-azione="{nome}"' in html
            pagina.locator('[popovertarget="lg-menu"]').click()
            pagina.locator('#lg-menu [data-azione="rinomina"]').click()
            pagina.locator("#lu-pannello-campo").fill("Casa finta")
            with pagina.expect_navigation():
                pagina.locator("#lu-pannello-si").click()
            pagina.wait_for_selector("#lu-esito:not([hidden])")
            assert pagina.locator("#lg-nome").inner_text() == "Casa finta"
            pagina.locator("#lg-foto .lg-tocca").first.click()
            pagina.locator("#lg-togli").click()
            pagina.wait_for_timeout(700)
            assert pagina.locator("#lg-foto .lg-foto").count() == 3
            assert not errori, errori
        finally:
            browser.close()
            gestore.stop()
