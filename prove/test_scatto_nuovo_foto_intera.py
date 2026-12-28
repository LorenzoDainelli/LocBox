from __future__ import annotations

import pytest

from prove.test_barra_alta_nel_browser import accendi
from prove.test_luoghi_nel_browser import apri
from prove.test_ritocca_nel_browser import importato
from prove.test_ritocco import _file_di
from prove.test_ritocco_strumento import _scatto_di

pytest.importorskip("playwright.sync_api")
__all__ = ["importato"]

MISURE = """() => {
    const foto = document.getElementById("lastra-principale");
    const lastra = foto.parentElement.getBoundingClientRect();
    return [foto.getBoundingClientRect().width, foto.naturalWidth, lastra.width];
}"""


def test_la_foto_si_vede_alla_sua_misura(request, monkeypatch):
    archivio = request.getfixturevalue("importato")
    scatto = _scatto_di(archivio, _file_di(archivio, "piccola.jpg"))
    accese = accendi(monkeypatch, "_navigazione.html", "scatto.html")
    next(accese)
    giro, browser, pagina, errori = apri(archivio, 1440, 810)
    try:
        pagina.goto(f"http://prova/scatto/{scatto}")
        pagina.wait_for_load_state("networkidle")
        larga, naturale, lastra = pagina.evaluate(MISURE)
        assert larga == pytest.approx(min(naturale, lastra - 140), abs=1)
    finally:
        browser.close()
        giro.stop()
        next(accese, None)
    assert not errori
