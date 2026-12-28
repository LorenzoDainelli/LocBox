from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from prove.test_albero_nuovo import _aperto, bosco  # noqa: F401
from prove.test_movimenti_nuovi import nuova  # noqa: F401
from prove.test_stampa_veloce import _jpeg

pytest.importorskip("playwright.sync_api")

SPIA = """() => {
    window.__mossi = [];
    const vera = Element.prototype.animate;
    Element.prototype.animate = function (...cose) {
        window.__mossi.push(`${this.id}.${this.getAttribute("class") || this.tagName}`);
        return vera.apply(this, cose);
    };
}"""


def mossi(pagina, fai, attesa=250):
    pagina.evaluate("window.__mossi = []")
    fai()
    pagina.wait_for_timeout(attesa)
    return " ".join(pagina.evaluate("window.__mossi"))


def test_le_impostazioni_si_muovono_e_non_lasciano_copie(nuova):  # noqa: F811
    nuova.add_init_script(f"({SPIA})()")
    nuova.goto("http://prova/impostazioni")
    nuova.wait_for_timeout(1200)
    tinte = nuova.locator(".im-tinte button")
    dopo = mossi(nuova, lambda: tinte.nth(3).click())
    assert "im-velo" in dopo
    assert "esce-una-copia" in mossi(nuova, lambda: nuova.get_by_role("link", name="Tasti").click())
    nuova.wait_for_timeout(600)
    primo = nuova.locator(".im-tastiera .im-usa").first
    assert "im-usa" in mossi(nuova, primo.click)
    nuova.locator("#apri-lente .cerca-frase").fill("copi")
    nuova.wait_for_timeout(700)
    nuova.locator("#apri-lente .cerca-frase").fill("")
    nuova.wait_for_timeout(700)
    assert nuova.locator(".esce-una-copia, .im-scia, .im-velo").count() == 0
    tinte.first.evaluate("t => t.click()")


def test_la_stampa_scorre_e_la_miniatura_tolta_esce(nuova, archivio_pieno, monkeypatch):  # noqa: F811
    from officina.web.server import app
    from officina.web.strade import stampa as strada

    monkeypatch.setattr(strada, "_stampa", None)
    cliente = TestClient(app, client=("127.0.0.1", 51000))
    for nome, misura in (("mare.jpg", (600, 400)), ("lago.jpg", (300, 200)), ("bosco.jpg", (450, 300))):
        cliente.post("/api/stampa/aggiungi", files=[("foto", (nome, _jpeg(*misura).getvalue(), "image/jpeg"))])
    nuova.add_init_script(f"({SPIA})()")
    nuova.goto("http://prova/stampa")
    nuova.locator(".st-vetro").first.wait_for()
    nuova.wait_for_timeout(900)
    assert "st-scia" in mossi(nuova, lambda: nuova.keyboard.press("ArrowRight"), 100)
    nuova.wait_for_timeout(500)
    assert nuova.locator(".st-scia").count() == 0
    nuova.locator(".st-altro summary").click()
    nuova.wait_for_timeout(300)
    assert "st-mini" in mossi(nuova, lambda: nuova.locator("#st-togli").click(), 500)
    nuova.wait_for_timeout(400)
    assert nuova.locator(".st-mini").count() == 2
    strada.la_stampa(archivio_pieno).ferma()


def test_il_pannello_del_nodo_sale_e_le_facce_arrivano(nuova, bosco):  # noqa: F811
    nuova.add_init_script(f"({SPIA})()")
    _aperto(nuova)
    sceglie = nuova.locator(".an-sat.figlio").nth(1)
    assert "pn-" in mossi(nuova, sceglie.click, 700)
    nuova.locator("#scheda-persone").click()
    nuova.wait_for_timeout(500)
    assert nuova.locator(".tela-persone").is_visible()


def test_le_novita_volano_verso_il_tasto(nuova, monkeypatch):  # noqa: F811
    from officina.programma import novita

    monkeypatch.setattr(novita, "da_leggere", lambda: novita.tutte()[:3])
    nuova.add_init_script(f"({SPIA})()")
    nuova.goto("http://prova/impostazioni#programma")
    nuova.wait_for_timeout(700)
    velo = nuova.locator("#velo-novita")
    nuova.wait_for_timeout(900)
    assert "foglio-novita" in mossi(nuova, lambda: velo.locator("[data-vai=tecnico]").click(), 700)
    assert nuova.locator(".foglio-novita").bounding_box()["width"] > 700
    velo.locator("[data-chiudi]").click()
    velo.wait_for(state="hidden")
    assert nuova.locator(".im [data-apri-novita]").count() == 1
