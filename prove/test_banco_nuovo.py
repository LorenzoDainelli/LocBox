from __future__ import annotations

import os

import pytest

from officina.web import prova_sul_video, tempi
from prove.test_barra_alta_nel_browser import accendi
from prove.test_pagine_nel_browser import _guarda, cliente, navigatore  # noqa: F401
from prove.test_prova_sul_video import _bravi, _prova, pronto, solo_facili  # noqa: F401


@pytest.fixture
def nuova(monkeypatch):
    yield from accendi(monkeypatch, "_navigazione.html", "banco-prove.html", "prova_sul_video.html")


def test_la_prova_mostra_voto_modi_e_rifai(request, nuova, cliente, navigatore, monkeypatch):  # noqa: F811
    finto = request.getfixturevalue("pronto")
    prova, _ = _prova(finto, _bravi(futuro=solo_facili, lontane_futuro=lambda f: True), monkeypatch)
    prova._corri(finto["file_id"], finto["chiave"], finto["video"])
    monkeypatch.setattr(prova_sul_video, "la_prova", lambda archivio: prova)
    letti = {}

    def leggi(pagina):
        pagina.locator(".bn-modo").first.wait_for()
        letti["modi"] = pagina.locator(".bn-modo").all_inner_texts()
        letti["voto"] = pagina.inner_text("#bn-voto")
        letti["numeri"] = pagina.inner_text("#bn-numeri")
        pagina.locator('#bn-verso [data-verso="risultati"]').click()
        letti["due"] = pagina.locator(".bn-modo").all_inner_texts()
        letti["rifai"] = pagina.inner_text("#bn-rifai")
        letti["chiuso"] = pagina.locator("#pv-tabelle").is_visible()

    assert _guarda(navigatore, cliente, "/prova-sul-video", leggi) == []
    assert letti["modi"][0].startswith("Come oggi") and len(letti["modi"]) > 3
    assert letti["voto"].endswith("%") and "Di troppo" in letti["numeri"]
    assert any("Memoria lunga" in riga for riga in letti["due"])
    assert letti["rifai"] == "Rifai la prova" and not letti["chiuso"]


def test_le_gare_e_i_tempi_sono_due_schede(nuova, cliente, navigatore):  # noqa: F811
    tempi.azzera()
    letti = {}

    def leggi(pagina):
        letti["modelli"] = pagina.locator(".bn-modello").count()
        pagina.wait_for_function("document.querySelector('[data-modelli-togli-percento]').textContent === '0%'")
        letti["tempi"] = pagina.locator("#tempi").is_visible()
        pagina.goto("http://prova/persone")
        pagina.goto("http://prova/banco-prove#tempi")
        pagina.locator(".bn-barre > div").first.wait_for()
        letti["barre"] = pagina.inner_text(".bn-barre")
        letti["gare"] = pagina.locator("#gare").is_visible()
        letti["sopra"] = pagina.inner_text("#bn-tempi-sopra")
        letti["sotto"] = pagina.evaluate("document.querySelector('#tempi').getBoundingClientRect().bottom <= innerHeight")
        letti["tasti"] = pagina.locator("#tempi button").all_inner_texts()
        if os.environ.get("FOTO_TEMPI"):
            pagina.wait_for_timeout(1200)
            pagina.screenshot(path=os.environ["FOTO_TEMPI"])

    assert _guarda(navigatore, cliente, "/banco-prove", leggi) == []
    assert letti["modelli"] == 5 and not letti["tempi"] and not letti["gare"]
    assert "Persone" in letti["barre"] and "ms" in letti["barre"]
    assert letti["sopra"].startswith("La più lenta è") and letti["sotto"]
    assert letti["tasti"] == ["Ricomincia"]
