from __future__ import annotations

import re
from itertools import pairwise

import pytest

from .test_barra_alta_nel_browser import accendi
from .test_luoghi_nel_browser import apri, prepara
from .test_web import cliente  # noqa: F401

PAGINE = ("_navigazione.html", "galleria.html", "_galleria_testa.html")


@pytest.fixture
def nuova(monkeypatch):
    yield from accendi(monkeypatch, *PAGINE)


def test_ha_tutti_gli_agganci_della_vecchia(cliente, nuova):
    fatta = cliente.get("/").text
    from officina.web.aspetto_nuovo import CARTELLA as cartella
    vecchia = (cartella / "galleria.html").read_text("utf-8") \
        + (cartella / "_galleria_testa.html").read_text("utf-8")
    sorgente = "".join((cartella / "nuovo" / nome).read_text("utf-8") for nome in PAGINE[1:])
    agganci = set(re.findall(r'\bid="([^"{]+)"|\s(data-[a-z-]+)', vecchia))
    persi = {a or b for a, b in agganci} - {"data-scheda", "data-pannello"}
    persi = {p for p in persi if p not in sorgente}
    assert not persi, persi
    assert 'id="griglia"' in fatta and "Senza etichetta" not in fatta


def test_filtri_e_selezione_nella_barra(archivio_pieno, nuova):
    prepara(archivio_pieno)
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        pagina.goto("http://prova/")
        pagina.wait_for_selector(".scheda")
        for largo in (1100, 1440, 1920):
            pagina.set_viewport_size({"width": largo, "height": 810})
            for chiave in ("nodi", "luoghi", "periodo", "tipo", "altro"):
                pagina.locator(f'[data-gruppo="{chiave}"] > summary').click()
                pagina.wait_for_timeout(320)
                sta = pagina.locator(f'[data-gruppo="{chiave}"] > .tendina-dentro').bounding_box()
                assert sta["x"] >= 0 and sta["x"] + sta["width"] <= largo, (largo, chiave, sta)
                assert sta["y"] + sta["height"] <= 810
                assert pagina.locator(".al-posto .tendina-filtro[open]").count() == 1
                pagina.keyboard.press("Escape")
            sfora = pagina.evaluate("""() => { const f = document.getElementById('fila-filtri').getBoundingClientRect();
                return [...document.querySelectorAll('#fila-filtri > :not(i)')].filter(x => x.offsetWidth
                    && x.getBoundingClientRect().right > f.right + 1).length }""")
            assert sfora == 0, largo
        pagina.set_viewport_size({"width": 1440, "height": 810})
        pagina.locator('[data-gruppo="tipo"] > summary').click()
        pagina.locator('[data-gruppo="tipo"] .voce-filtro', has_text="Live").click()
        pagina.wait_for_selector(".ga-via")
        assert "tipo=live" in pagina.url or "genere=live" in pagina.url
        pagina.locator(".ga-via").click()
        pagina.wait_for_selector(".ga-via", state="detached")

        pagina.wait_for_function("""() => document.querySelector('.scheda')
            && !document.querySelector('#griglia').getAnimations({ subtree: true })
                .some((moto) => moto.playState === 'running')""")
        pagina.locator(".scheda .scelta").first.click(force=True)
        barra = pagina.locator("#barra-selezione")
        barra.wait_for(state="visible")
        assert pagina.locator("[data-conto]").inner_text() == "1 scelto"
        pagina.locator('[data-gruppo="az-cuore"] > summary').click()
        pagina.keyboard.press("Escape")
        assert barra.is_visible()
        pagina.locator("[data-lascia]").click()
        barra.wait_for(state="hidden")

        pagina.mouse.move(700, 300)
        assert pagina.evaluate("getComputedStyle(document.querySelector('.ga-misura')).opacity") == "0"
        pagina.mouse.move(80, 780)
        pagina.wait_for_timeout(700)
        assert pagina.evaluate("getComputedStyle(document.querySelector('.ga-misura')).opacity") == "1"
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


def test_due_animazioni_e_filtri_in_mezzo(archivio_pieno, nuova):
    prepara(archivio_pieno)
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 600)
    try:
        pagina.goto("http://prova/")
        pagina.wait_for_selector(".scheda")
        for largo in (1100, 1280, 1440, 1920):
            pagina.set_viewport_size({"width": largo, "height": 600})
            pagina.wait_for_timeout(120)
            posti = [v.bounding_box() for v in pagina.locator("#fila-filtri > .tendina-filtro").all()]
            fila = pagina.locator("#fila-filtri").bounding_box()
            sinistra = posti[0]["x"] - fila["x"]
            destra = fila["x"] + fila["width"] - posti[-1]["x"] - posti[-1]["width"]
            assert sinistra >= 0 and abs(sinistra - destra) < 40, (largo, sinistra, destra)
            vuoti = {round(b["x"] - a["x"] - a["width"]) for a, b in pairwise(posti)}
            assert vuoti == {4 if largo <= 1180 else 14}, (largo, vuoti)
        pillola = pagina.locator("#fila-filtri > .ba-pillola")

        def visto(dove):
            return float(dove.evaluate("(x) => getComputedStyle(x).opacity"))

        persone = pagina.locator('[data-gruppo="persone"] > summary')
        persone.hover()
        pagina.wait_for_timeout(700)
        assert visto(persone.locator(".ga-trova")) == 1 and visto(persone.locator(".ga-norma")) == 0
        assert visto(pillola) == 0
        pagina.locator('[data-gruppo="tipo"] > summary').hover()
        pagina.wait_for_timeout(700)
        assert visto(pillola) == 1 and visto(persone.locator(".ga-trova")) == 0
        pagina.goto("http://prova/?da_fare=1")
        pagina.locator(".ga-chip", has_text="senza etichetta").click()
        pagina.wait_for_selector(".ga-chip", state="detached")
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


@pytest.fixture
def scatto_nuovo(monkeypatch):
    yield from accendi(monkeypatch, "_navigazione.html", "scatto.html")


def test_lo_scatto_ha_tutti_i_comandi_della_vecchia(cliente, monkeypatch):
    def comandi(testo):
        return set(re.findall(r'\sid="([^"]+)"|\s(data-[a-z0-9-]+)', testo.split("<main", 1)[0].split("</head>")[-1]
                              + testo.split("<main", 1)[1]))

    for _ in accendi(monkeypatch, "_navigazione.html"):
        prima = {numero: comandi(cliente.get(f"/scatto/{numero}").text) for numero in range(1, 25)}
    for _ in accendi(monkeypatch, "_navigazione.html", "scatto.html"):
        for numero, vecchi in prima.items():
            risposta = cliente.get(f"/scatto/{numero}")
            assert risposta.status_code == 200
            persi = vecchi - comandi(risposta.text) - {("", "data-natale")}
            assert not persi, (numero, persi)


def test_gli_scatti_vicini(cliente):
    intorno = cliente.get("/api/scatto/3/intorno").json()["scatti"]
    assert 3 in [s["id"] for s in intorno] and all(s["file"] for s in intorno)
    assert cliente.get("/api/scatto/3/intorno?senza_data=1").json() == {"scatti": []}


def test_lo_scatto_nel_browser(archivio_pieno, scatto_nuovo):
    prepara(archivio_pieno)
    gestore, browser, pagina, errori = apri(archivio_pieno, 1100, 760)
    try:
        pagina.goto("http://prova/scatto/3")
        pagina.wait_for_selector(".sc-nastro a[aria-current]")
        for largo in (1100, 1440):
            pagina.set_viewport_size({"width": largo, "height": 760})
            pagina.wait_for_timeout(150)
            assert pagina.evaluate("document.documentElement.scrollWidth <= innerWidth")
            sotto = pagina.locator(".sc-fila").bounding_box()
            foto = pagina.locator("#lastra-principale").bounding_box()
            assert foto["y"] >= 60 and foto["y"] + foto["height"] <= sotto["y"]
            assert sotto["y"] + sotto["height"] <= 760
        pagina.locator("[data-apri-info]").click()
        pagina.wait_for_timeout(500)
        scheda, foto = pagina.locator("#ft-info").bounding_box(), pagina.locator("#lastra-principale").bounding_box()
        assert foto["x"] + foto["width"] <= scheda["x"]
        pagina.locator("[data-apri-nodi]").click()
        assert pagina.locator("#ft-nodi").is_visible() and not pagina.locator("#ft-info").is_visible()
        pagina.locator("[data-apri-altro]").click()
        assert pagina.locator("[data-stella] .sc-no").is_visible()
        pagina.keyboard.press("Escape")
        pagina.locator("[data-menu-altro]").wait_for(state="hidden")
        pagina.locator("[data-pieno]").click()
        assert not pagina.locator("header.alta").is_visible()
        pagina.keyboard.press("ArrowRight")
        pagina.wait_for_url(lambda dove: not dove.endswith("/3"))
        assert not pagina.locator("header.alta").is_visible()
        pagina.keyboard.press("Escape")
        assert pagina.locator("header.alta").is_visible() and "/scatto/" in pagina.url
        pagina.keyboard.press("Escape")
        pagina.wait_for_selector("#griglia")
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()
