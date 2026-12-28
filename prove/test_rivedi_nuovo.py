from __future__ import annotations

import pytest

from prove.test_barra_alta_nel_browser import accendi
from prove.test_luoghi_nel_browser import apri
from prove.test_miglioria import _riga, cartella, importato
from prove.test_rivedi_scelte_in_sospeso import _due, _una

sync_api = pytest.importorskip("playwright.sync_api")
__all__ = ["cartella", "importato"]


@pytest.fixture
def nuova(monkeypatch):
    yield from accendi(monkeypatch, "_navigazione.html", "miglioramento-rivedi.html")


def test_la_striscia_le_scelte_e_la_tendina(request, nuova):
    archivio = request.getfixturevalue("importato")
    ids = _due(archivio)
    giro, browser, pagina, errori = apri(archivio, 1440, 810)
    try:
        pagina.goto(f"http://prova/miglioramento/rivedi?quale={ids[0]}")
        pagina.wait_for_load_state("networkidle")
        striscia = pagina.locator("[data-rv-striscia] button")
        assert striscia.count() == 2
        ho_finito = pagina.locator("[data-rv-alto] [data-ho-finito]")
        assert not ho_finito.is_visible()
        pagina.locator('[data-modo="tendina"]').click()
        assert pagina.locator("#rivedi-due.tendina").count() == 1
        striscia.nth(1).click()
        pagina.wait_for_url(f"**quale={ids[1]}")
        pagina.wait_for_load_state("networkidle")
        pagina.locator('[data-modo="affiancate"]').click()
        assert pagina.locator("#rivedi-due.tendina").count() == 0
        pagina.locator('[data-decidi="rifiuta"]').click()
        pagina.wait_for_url(f"**quale={ids[0]}")
        sync_api.expect(striscia.nth(1)).to_have_class("rifiuta")
        assert ho_finito.is_visible()
        pagina.keyboard.press("a")
        pagina.locator(".rv-decise").wait_for()
        assert {riga["in_sospeso"] for riga in _riga(archivio, "da_rivedere")} == {"approva", "rifiuta"}
    finally:
        browser.close()
        giro.stop()
    assert not errori


def test_una_sola_non_ha_le_frecce(request, nuova):
    archivio = request.getfixturevalue("importato")
    _una(archivio)
    giro, browser, pagina, errori = apri(archivio, 1440, 810)
    try:
        pagina.goto("http://prova/miglioramento/rivedi")
        pagina.wait_for_load_state("networkidle")
        assert not pagina.locator(".rv-va:visible").count()
        assert pagina.locator("[data-restano]").inner_text().endswith("ne resta 1 da decidere")
    finally:
        browser.close()
        giro.stop()
    assert not errori
