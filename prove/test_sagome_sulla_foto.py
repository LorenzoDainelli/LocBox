from __future__ import annotations

import pytest

from officina.archivio.database import uno

from .test_barra_alta_nel_browser import accendi
from .test_etichetta_nuova import PAGINE
from .test_sagome_nel_browser import (  # noqa: F401
    _apri,
    _apri_l_editor,
    _punto,
    cliente,
    con_sam,
    pronto,
    turno_pulito,
)


@pytest.fixture
def nuova(monkeypatch):
    yield from accendi(monkeypatch, *PAGINE)


@pytest.fixture
def scatto_pronto(request):
    return request.getfixturevalue("pronto")


def _sagome(dati):
    with dati["archivio"].lettura() as c:
        return uno(c, "SELECT count(*) AS q FROM sagome")["q"]


def test_la_foto_e_grande_e_si_salva(nuova, cliente, scatto_pronto, con_sam):  # noqa: F811
    with sync() as p:
        browser, pagina, errori = _apri(p, cliente, 1440, 810)
        _apri_l_editor(pagina, scatto_pronto)
        assert pagina.locator("#sg-palco").bounding_box()["width"] == 1440
        x, y = _punto(pagina, 0.5, 0.5)
        pagina.mouse.click(x, y)
        pagina.wait_for_timeout(900)
        pagina.locator("#sg-salva").click()
        pagina.wait_for_timeout(700)
        assert _sagome(scatto_pronto) == 1
        pagina.locator(".sn-nome").click()
        assert pagina.locator("#sg-elenco").is_visible()
        pagina.keyboard.press("Escape")
        assert pagina.locator("#sg-elenco").is_hidden() and pagina.locator(".sg-velo").count() == 1
        pagina.get_by_label("Altro", exact=True).click()
        pagina.locator("#sg-togli-tutte").wait_for(state="visible")
        pagina.locator("#sg-bordo").uncheck()
        pagina.keyboard.press("Escape")
        pagina.locator(".sg-velo button[data-strumento=pennello]").click()
        assert pagina.locator("#sg-raggio").is_visible()
        pagina.keyboard.press("Escape")
        pagina.wait_for_selector(".sg-velo", state="detached")
        assert not errori, errori
        browser.close()


def test_chi_vuole_tiene_l_originale(nuova, cliente, scatto_pronto, con_sam):  # noqa: F811
    with sync() as p:
        browser, pagina, errori = _apri(p, cliente, 1440, 810)
        pagina.add_init_script('localStorage.setItem("sagome.vista", "originale")')
        _apri_l_editor(pagina, scatto_pronto)
        assert pagina.locator(".sg-lato").is_visible() and not pagina.locator(".sn-nome").count()
        assert not errori, errori
        browser.close()


def sync():
    from playwright.sync_api import sync_playwright

    return sync_playwright()
