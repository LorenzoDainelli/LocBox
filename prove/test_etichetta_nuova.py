from __future__ import annotations

import re

import pytest

from officina.archivio.database import tutti, uno
from officina.modello import nodi

from .test_barra_alta_nel_browser import accendi
from .test_luoghi_nel_browser import apri, prepara

PAGINE = ("_navigazione.html", "officina.html")


@pytest.fixture
def nuova(monkeypatch):
    yield from accendi(monkeypatch, *PAGINE)


@pytest.fixture
def pronto(archivio_pieno):
    prepara(archivio_pieno)
    c = archivio_pieno.connessione
    gite = nodi.crea(c, "Gite finte", None)
    numeri = {"gite": gite, "mare": nodi.crea(c, "Marea finta", gite), "monte": nodi.crea(c, "Monte finto", gite)}
    c.commit()
    return numeri


def _aperta(pagina):
    pagina.goto("http://prova/officina")
    pagina.wait_for_selector("#media")
    pagina.wait_for_timeout(500)


def test_ha_tutti_gli_agganci_della_vecchia():
    from officina.web.aspetto_nuovo import CARTELLA as cartella

    vecchia = (cartella / "officina.html").read_text("utf-8")
    nuova = (cartella / "nuovo" / "officina.html").read_text("utf-8")
    inizio = vecchia.index("{% block sopra_l_albero %}")
    testa = vecchia[inizio:vecchia.index("{% endblock %}", inizio)]
    persi = set(re.findall(r'\bid="([^"{]+)"', testa)) - set(re.findall(r'\bid="([^"{]+)"', nuova))
    assert not persi, persi


def test_si_scrive_e_si_etichetta(archivio_pieno, pronto, nuova):
    c = archivio_pieno.connessione
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        _aperta(pagina)
        assert pagina.locator("#tela").is_hidden()
        foto, tre = pagina.locator("#scena").bounding_box(), pagina.locator("#tre").bounding_box()
        assert foto["width"] > 900 and foto["x"] + foto["width"] <= tre["x"]
        primo = pagina.locator("#conta").inner_text()
        pagina.keyboard.press("Control+f")
        pagina.keyboard.type("mar")
        assert pagina.locator("#risultati [data-ris]").first.inner_text().startswith("Marea finta")
        pagina.keyboard.press("Enter")
        pagina.wait_for_selector("#pillole .et-mio")
        pagina.keyboard.type("piaz")
        pagina.keyboard.press("Enter")
        pagina.wait_for_selector("#pillole-luogo .et-mio")
        pagina.wait_for_timeout(500)
        assert uno(c, "SELECT count(*) AS q FROM etichette WHERE nodo_id = ? AND stato = 'si'", pronto["mare"])["q"] == 1
        pagina.keyboard.type("Lago finto")
        pagina.keyboard.press("Enter")
        pagina.locator(".et-finestrina [data-ramo]").first.click()
        pagina.locator(".et-finestrina [type=submit]").click()
        pagina.wait_for_timeout(700)
        assert "Lago finto" in pagina.locator("#pillole").inner_text()
        assert uno(c, "SELECT genitore_id AS g FROM nodi WHERE nome = 'Lago finto'")["g"] == pronto["gite"]
        pagina.locator("#pillole .et-mio", has_text="Marea").click()
        pagina.wait_for_timeout(400)
        assert not tutti(c, "SELECT 1 FROM etichette WHERE nodo_id = ? AND stato = 'si'", pronto["mare"])
        pagina.locator("#et-avanti").click()
        pagina.wait_for_timeout(700)
        assert pagina.locator("#conta").inner_text() != primo
        pagina.locator("#b-intero").click()
        pagina.wait_for_timeout(200)
        assert pagina.locator("#et-avanti").is_hidden() and pagina.locator("#media").is_visible()
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


def _senza_sam(pagina):
    for dove in ("**/api/sagome/*/guarda", "**/api/sagome/video/*/prepara"):
        pagina.route(dove, lambda rotta: rotta.fulfill(json={"larghezza": 1600, "altezza": 1200, "dove": "cpu"}))


def test_il_clic_sulla_foto_apre_le_sagome(archivio_pieno, pronto, nuova):
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        _senza_sam(pagina)
        _aperta(pagina)
        pagina.locator("#media").click()
        pagina.locator(".et-avviso", has_text="Prima scegli").wait_for()
        assert pagina.locator(".sg-sulla-foto").count() == 0
        pagina.keyboard.press("Control+f")
        pagina.keyboard.type("mar")
        pagina.keyboard.press("Enter")
        pagina.wait_for_selector("#pillole .et-mio")
        pagina.locator("#media").dblclick()
        pagina.wait_for_timeout(500)
        assert pagina.locator(".sg-sulla-foto").count() == 0
        assert pagina.locator("body.et-intero").count() == 1
        pagina.keyboard.press("Escape")
        pagina.locator("#media").click()
        pagina.wait_for_selector(".sg-sulla-foto #sg-salva")
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


def test_la_vista_albero_resta_e_si_ricorda(archivio_pieno, pronto, nuova):
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        _aperta(pagina)
        pagina.locator("#et-vista").click()
        assert pagina.locator("#tela .et-nodo").count() >= 3
        assert pagina.locator("#schede").is_visible()
        _aperta(pagina)
        assert pagina.locator("#tela").is_visible()
        pagina.locator('#tela .et-nodo[data-nodo]', has_text="Monte finto").click()
        pagina.wait_for_selector("#pillole .et-mio")
        assert pagina.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


def test_il_clic_su_un_video_apre_le_sagome_ma_i_comandi_restano_suoi(archivio_pieno, pronto, nuova):
    video = uno(archivio_pieno.connessione, "SELECT id FROM scatti WHERE genere = 'video' LIMIT 1")["id"]
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        _senza_sam(pagina)
        pagina.goto(f"http://prova/officina?scatto={video}")
        pagina.wait_for_selector("video#media")
        pagina.wait_for_timeout(500)
        posto = pagina.locator("#media").bounding_box()
        in_mezzo = posto["x"] + posto["width"] / 2
        pagina.mouse.click(in_mezzo, posto["y"] + posto["height"] - 60)
        pagina.wait_for_timeout(400)
        assert pagina.locator(".et-avviso", has_text="Prima scegli").count() == 0
        pagina.mouse.click(in_mezzo, posto["y"] + posto["height"] / 3)
        pagina.locator(".et-avviso", has_text="Prima scegli").wait_for()
        assert pagina.evaluate("document.getElementById('media').paused")
    finally:
        browser.close()
        gestore.stop()
