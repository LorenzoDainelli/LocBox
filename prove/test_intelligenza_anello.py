from __future__ import annotations

import re

import pytest

from .test_barra_alta_nel_browser import accendi
from .test_luoghi_nel_browser import apri

PAGINE = ("_navigazione.html", "intelligenza.html")


@pytest.fixture
def nuova(monkeypatch):
    yield from accendi(monkeypatch, *PAGINE)


def test_tutti_i_comandi_restano(archivio_pieno, monkeypatch):
    from fastapi.testclient import TestClient

    from officina.web.server import app

    cliente = TestClient(app, client=("127.0.0.1", 51000))
    segni = r'\s(?:data-[a-z-]+|id|formaction|action|value|name)(?:="[^"]*")?'
    vecchia = set(re.findall(segni, cliente.get("/intelligenza").text.partition("data-ia")[2]))
    acceso = accendi(monkeypatch, *PAGINE)
    next(acceso)
    adesso = set(re.findall(segni, cliente.get("/intelligenza").text.partition("data-ia")[2]))
    next(acceso, None)
    persi = {uno for uno in vecchia - adesso if "data-passo" not in uno}
    assert len(vecchia) > 10 and not persi, persi


def test_l_anello_segue_il_lavoro_scelto(archivio_pieno, nuova):
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        pagina.goto("http://prova/intelligenza")
        pagina.wait_for_selector(".ia-carta.aperta")
        assert pagina.locator(".ia-carta.aperta").count() == 1
        pagina.locator('[data-lavoro="corpi"] h2').click()
        assert pagina.locator('[data-lavoro="corpi"] .ia-dice p').is_visible()
        assert pagina.locator('[data-lavoro="impronte"] .ia-dice p').is_hidden()
        assert pagina.locator("[data-in-nome]").inner_text() == "I corpi"
        assert re.fullmatch(r"\d+%", pagina.locator("[data-in-quanto]").inner_text())
        assert pagina.locator("[data-arco]").count() == 4
        assert pagina.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


def test_l_anello_non_dice_cento_se_restano_oggetti_o_parti(archivio_pieno, nuova, monkeypatch):
    from fastapi.testclient import TestClient

    from officina.web.server import app
    from officina.web.strade import intelligenza

    veri = intelligenza.quanti_mancano_ia(archivio_pieno)
    monkeypatch.setattr(intelligenza, "quanti_mancano_ia", lambda archivio: {
        **veri, "totale": 100, "impronte": 0, "pezzi": 25, "volti": 0, "scritte": 0,
        "corpi": 300, "corpi_da_guardare": 0})
    testo = TestClient(app, client=("127.0.0.1", 51000)).get("/intelligenza").text
    quote = dict(re.findall(r'data-arco="(\w+)" data-quota="([\d.]+)"', testo))
    assert {k: float(v) for k, v in quote.items()} == {
        "impronte": 80.0, "volti": 100.0, "corpi": 25.0, "scritte": 100.0}


def test_accendere_i_volti_piccoli_aggiorna_l_anello(archivio_pieno, nuova, monkeypatch):
    from officina.web.strade import intelligenza

    veri = intelligenza.quanti_mancano_ia(archivio_pieno)
    monkeypatch.setattr(intelligenza, "quanti_mancano_ia", lambda archivio: {
        **veri, "totale": 100, "volti": 60 if archivio.impostazione("volti_piccoli") else 0})
    monkeypatch.setattr(intelligenza.volti_rilevatore, "cosa_manca", lambda *_: "")
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        pagina.goto("http://prova/intelligenza")
        volti = pagina.locator('[data-lavoro="volti"]')
        assert pagina.locator('[data-arco="volti"]').get_attribute("data-quota") == "100.0"
        assert volti.locator("[data-scelta]").is_disabled()
        volti.locator("h2").click()
        pagina.locator('[data-in-lente="volti_piccoli"]').click()
        pagina.locator('[data-arco="volti"][data-quota="40.0"]').wait_for(state="attached")
        assert "Mancano 60 scatti" in volti.locator(".ia-stato").inner_text()
        assert volti.locator("[data-scelta]").is_enabled()
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


def test_nei_corpi_si_legge_il_passo_e_non_la_somma(archivio_pieno, nuova, monkeypatch):
    from officina.web.strade import intelligenza

    vera = intelligenza.come_va_la_fila_ia
    passi = [{"nome": n, "titolo": t, "percento": p, "adesso": p > 0, "fatti": f, "totale": 474}
             for n, t, p, f in (("corpi", "Corpi", 77, 365), ("figure", "Figure", 0, 0))]
    monkeypatch.setattr(intelligenza, "come_va_la_fila_ia", lambda: {
        **vera(), "sta_lavorando": True, "scelti": ["corpi"], "adesso": "corpi",
        "lavori": {**vera()["lavori"], "corpi": {
            "sta_lavorando": True, "fatti": 365, "totale": 948, "percento": 38,
            "quanto_manca": "circa 2.1 ore", "modelli": passi}}})
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        pagina.goto("http://prova/intelligenza")
        pagina.locator("[data-in-nome]", has_text="passo").wait_for()
        assert pagina.locator("[data-in-nome]").inner_text() == (
            "I corpi, passo 1 di 2: Corpi, 365 di 474, circa 2.1 ore per questo passo")
        assert pagina.evaluate("document.documentElement.scrollWidth <= innerWidth")
        pagina.screenshot(path="/dev/shm/y/passo.png")
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()
