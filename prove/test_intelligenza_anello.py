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
