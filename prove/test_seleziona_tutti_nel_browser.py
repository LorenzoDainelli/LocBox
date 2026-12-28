from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sync_api = pytest.importorskip("playwright.sync_api")


def _apri(p, cliente, spediti):
    pronto = Path("/opt/pw-browsers/chromium")
    try:
        browser = p.chromium.launch(executable_path=str(pronto) if pronto.exists() else None)
    except sync_api.Error as guasto:
        pytest.skip(f"niente browser: {guasto}")
    pagina = browser.new_page(viewport={"width": 1400, "height": 900})

    def passa(rotta):
        richiesta = rotta.request
        if richiesta.url.endswith("/scatti/in-blocco"):
            spediti.append(json.loads(richiesta.post_data))
            rotta.fulfill(status=500, json={"errore": "prova"})
            return
        risposta = cliente.request(richiesta.method, richiesta.url.replace("http://prova", ""),
                                   content=richiesta.post_data_buffer)
        rotta.fulfill(status=risposta.status_code, body=risposta.content,
                      headers={k: v for k, v in risposta.headers.items()
                               if k.lower() not in ("content-length", "content-encoding")})

    pagina.route("http://prova/**", passa)
    pagina.goto("http://prova/")
    pagina.wait_for_selector(".scheda .scelta")
    pagina.evaluate("""async () => {
        const { avviaGalleria } = await import('/statici/js/galleria.js');
        document.querySelector('.griglia').replaceWith(document.querySelector('.griglia').cloneNode(false));
        const barra = document.getElementById('barra-selezione');
        barra.replaceWith(barra.cloneNode(true));
        window.laGalleria = avviaGalleria(5000);
    }""")
    pagina.locator(".scheda .scelta").nth(0).click()
    pagina.locator("[data-tutti]").click()
    return browser, pagina


@pytest.fixture
def cliente(archivio_pieno):
    from officina.web.server import app

    return TestClient(app, client=("127.0.0.1", 51000))


def test_con_tutti_i_risultati_il_conto_dice_quanti_sono_davvero(cliente):
    spediti = []
    with sync_api.sync_playwright() as p:
        browser, pagina = _apri(p, cliente, spediti)
        assert pagina.locator("[data-conto]").inner_text().startswith("5.000")
        assert not pagina.locator("[data-tutti]").is_visible()
        pagina.evaluate("document.querySelector('[data-fuori]').click()")
        pagina.wait_for_selector("#avviso-blocco:not([hidden])")
        browser.close()
    assert spediti[0]["tutti_i_risultati"] is True


@pytest.mark.parametrize("ripensa", ["toglie_uno", "esc"])
def test_se_cambio_la_selezione_non_vale_piu_per_tutti(cliente, ripensa):
    spediti = []
    with sync_api.sync_playwright() as p:
        browser, pagina = _apri(p, cliente, spediti)
        if ripensa == "esc":
            pagina.keyboard.press("Escape")
        pagina.locator(".scheda .scelta").nth(1).click()
        scelti = pagina.evaluate("[...window.laGalleria.selezione]")
        pagina.evaluate("document.querySelector('[data-fuori]').click()")
        pagina.wait_for_selector("#avviso-blocco:not([hidden])")
        browser.close()
    assert spediti[0]["tutti_i_risultati"] is False
    assert spediti[0]["scatti"] == scelti
