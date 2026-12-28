from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from prove.test_barra_alta_nel_browser import accendi
from prove.test_luoghi_nel_browser import apri
from prove.test_stampa_veloce import _jpeg

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture
def nuova(monkeypatch):
    yield from accendi(monkeypatch, "_navigazione.html", "stampa.html", "perche-mancano.html")


@pytest.fixture
def pagina(archivio_pieno, nuova):
    giro, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    yield pagina
    browser.close()
    giro.stop()
    assert not errori


def test_un_clic_sceglie_e_il_doppio_clic_ingrandisce_senza_scegliere(archivio_pieno, pagina, monkeypatch):
    from officina.web.server import app
    from officina.web.strade import stampa as strada

    monkeypatch.setattr(strada, "_stampa", None)
    cliente = TestClient(app, client=("127.0.0.1", 51000))
    for nome, misura in (("mare.jpg", (600, 400)), ("lago.jpg", (400, 300))):
        cliente.post("/api/stampa/aggiungi", files=[("foto", (nome, _jpeg(*misura).getvalue(), "image/jpeg"))])
    stampa = strada.la_stampa(archivio_pieno)
    prima = stampa.come_va()["foto"][0]
    fatta = stampa.file_di(prima, "seedvr2")
    fatta.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", tuple(prima["arrivo"]), (0, 90, 200)).save(fatta)
    stampa._segna_le_fatte()

    def scelta():
        return stampa.come_va()["foto"][0]["scelta"]

    pagina.goto("http://prova/stampa")
    vetro = pagina.locator(".st-vetro").nth(1)
    vetro.wait_for()
    pagina.wait_for_timeout(500)
    larga = pagina.locator(".st-vetro img").nth(1).bounding_box()["width"]
    vetro.dblclick()
    pagina.wait_for_timeout(600)
    assert scelta() is None
    assert pagina.locator(".st-vetro img").nth(1).bounding_box()["width"] > larga
    vetro.click()
    sync_api.expect(pagina.locator("#st-approvate")).to_have_text("1")
    assert scelta() == "seedvr2"
    vetro.click()
    sync_api.expect(pagina.locator("#st-approvate")).to_have_text("0")
    assert scelta() is None
    pagina.keyboard.press("ArrowRight")
    assert pagina.locator("#st-nome").inner_text() == "lago.jpg"
    assert not pagina.locator(".st-pannello button").count()
    strada.la_stampa(archivio_pieno).ferma()


def test_i_mucchi_e_togli_tutti_chiede_prima(pagina, monkeypatch):
    from officina.impronte import perche

    vera = perche.guarda

    def finta(archivio):
        cosa = vera(archivio)
        for posto, voce in enumerate(cosa["scatti"][:3]):
            voce["prova"] = {**voce["prova"], "esito": "rotto"}
            voce["inizio_di"] = 1 if posto == 0 else None
            voce["gemello_di"] = None
        return cosa

    monkeypatch.setattr(perche, "guarda", finta)
    chieste = []
    pagina.goto("http://prova/intelligenza/perche-mancano")
    pagina.route("**/togli-dal-programma", lambda rotta: (chieste.append(rotta.request.url), rotta.fulfill(
        status=200, content_type="application/json", body="{}")))
    mucchi = pagina.locator(".mn-mucchi button")
    assert [m.split("\n")[0] for m in mucchi.all_inner_texts()] == ["Copie rovinate", "Rotti", "Adesso si aprono"]
    mucchi.nth(1).click()
    assert pagina.locator(".mn-t:visible").count() == 2
    pagina.locator(".mn-t:visible").first.click()
    assert pagina.locator(".mn-solo [data-pm-via-chiedi]").is_visible()
    pagina.get_by_text("Scegli tutti e 2").click()
    pagina.get_by_text("Togli 2 dal programma").click()
    assert not chieste
    pagina.get_by_text("Sì, toglili").click()
    pagina.get_by_text("Fatto. I file sul disco sono rimasti dov'erano.").wait_for()
    assert len(chieste) == 2
