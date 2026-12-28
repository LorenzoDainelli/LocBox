from __future__ import annotations

import re

import pytest

from officina.web import miglioramento as miglioramento_web

from .test_barra_alta_nel_browser import accendi
from .test_miglioramento_leggero import grande  # noqa: F401
from .test_ritocca_nel_browser import _apri

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture
def nuova(monkeypatch):
    yield from accendi(monkeypatch, "_navigazione.html", "miglioramento.html")


@pytest.fixture
def con_la_previsione(request, monkeypatch):
    cliente = request.getfixturevalue("grande")
    monkeypatch.setattr(miglioramento_web, "quanto_manca", lambda *argomenti: {
        "quanti": 450, "secondi": 4300.0, "riga": "Mancano circa 1 ora e 10 minuti.", "errore": ""})
    return cliente


def test_ha_tutti_i_comandi_della_vecchia(con_la_previsione, monkeypatch):
    segni = r'(?:\sid|\sdata-mg-[a-z]+|\saction|\saria-controls)="[^"]*"'
    vecchia = set(re.findall(segni, con_la_previsione.get("/miglioramento").text))
    acceso = accendi(monkeypatch, "_navigazione.html", "miglioramento.html")
    next(acceso)
    nuova_ = set(re.findall(segni, con_la_previsione.get("/miglioramento").text))
    persi = {uno for uno in vecchia - nuova_ if "mg-" in uno or "miglioramento" in uno}
    next(acceso, None)
    assert vecchia and not persi, persi


def test_la_vetrina_e_le_schede_restano_vive_dopo_un_rinfresco(nuova, con_la_previsione):
    with sync_api.sync_playwright() as p:
        browser, pagina, errori = _apri(p, con_la_previsione)
        pagina.set_viewport_size({"width": 1440, "height": 810})
        pagina.goto("http://prova/miglioramento")
        pagina.wait_for_selector(".qa-scheda")
        assert pagina.locator(".mv-dura").inner_text() == "1 ora e 12 minuti"
        assert "450 file da fare" in pagina.locator(".mv-quanti").inner_text()
        pagina.evaluate("document.dispatchEvent(new CustomEvent('miglioramento-cambiato'))")
        pagina.wait_for_timeout(1500)
        pagina.locator('[data-mg-scheda="coda"]').click()
        pagina.wait_for_selector("#mg-coda:not([hidden])")
        assert pagina.locator("#riquadro-miglioramento").is_hidden()
        assert pagina.locator(".mv-barra .ba-pillola").count() == 1
        assert pagina.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not [e for e in errori if "404" not in e], errori
        browser.close()
