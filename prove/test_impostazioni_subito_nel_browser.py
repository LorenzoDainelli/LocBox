from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from prove.test_sagome_nel_browser import _apri

sync_api = pytest.importorskip("playwright.sync_api")

IN_VISTA = """() => [...document.querySelectorAll('#pagina-impostazioni section[data-im-s]')]
    .filter((s) => s.getClientRects().length).map((s) => s.id)"""
SI_MUOVE = """(id) => document.getAnimations()
    .filter((m) => m.playState === 'running' && m.effect.target?.closest(`section#${id}`)).length"""


@pytest.fixture
def cliente(archivio, monkeypatch):
    from officina.archivio import accesso
    from officina.web.server import app

    monkeypatch.setattr(accesso, "aperto", lambda: archivio)
    return TestClient(app, client=("127.0.0.1", 51000))


@pytest.mark.parametrize("indirizzo, atteso", [
    ("", "aspetto"), ("#c3", "aspetto"), ("#c2", "foto-e-video"), ("#c5", "copie-e-dati"),
    ("#c6", "sicurezza"), ("#c7", "programma"), ("#novita", "programma"),
    ("#programma", "programma"), ("#tasti", "tasti"), ("#boh", "aspetto")])
def test_ogni_indirizzo_apre_la_sua_parte_anche_quelli_di_prima(cliente, indirizzo, atteso):
    with sync_api.sync_playwright() as p:
        browser, pagina, errori = _apri(p, cliente, 1440, 900)
        pagina.goto("http://prova/impostazioni" + indirizzo)
        pagina.wait_for_load_state("networkidle")
        assert pagina.evaluate(IN_VISTA) == [atteso]
        assert pagina.locator("[data-im-vai][aria-current]").get_attribute("data-im-vai") == atteso
        assert not errori, errori
        browser.close()


def test_senza_lo_script_si_vede_comunque_la_prima_parte(cliente):
    with sync_api.sync_playwright() as p:
        browser, pagina, _ = _apri(p, cliente, 1440, 900)
        pagina.route(lambda u: "impostazioni_alto.js" in u, lambda strada: strada.abort())
        pagina.goto("http://prova/impostazioni")
        assert pagina.evaluate(IN_VISTA) == ["aspetto"]
        browser.close()


def test_scegliendo_una_parte_entra_lei_e_basta(cliente):
    with sync_api.sync_playwright() as p:
        browser, pagina, errori = _apri(p, cliente, 1440, 900)
        pagina.goto("http://prova/impostazioni")
        pagina.wait_for_load_state("networkidle")
        pagina.wait_for_timeout(1500)
        assert pagina.evaluate(SI_MUOVE, "aspetto") == 0
        pagina.locator('[data-im-vai="sicurezza"]').click()
        assert pagina.evaluate(SI_MUOVE, "sicurezza") > 0
        pagina.wait_for_timeout(1200)
        assert pagina.evaluate(IN_VISTA) == ["sicurezza"]
        assert pagina.evaluate(SI_MUOVE, "sicurezza") == 0
        assert not errori, errori
        browser.close()


def test_le_voci_del_programma_ci_sono_solo_dentro_il_programma(cliente):
    voce = '[data-solo-nel-programma]:has([data-programma="chiave"])'
    with sync_api.sync_playwright() as p:
        browser, pagina, _ = _apri(p, cliente, 1440, 900)
        pagina.goto("http://prova/impostazioni#foto-e-video")
        pagina.wait_for_load_state("networkidle")
        assert not pagina.locator(voce).is_visible()
        pagina.evaluate("""() => {
            window.pywebview = { api: new Proxy({}, { get: () => async () => null }) };
            window.dispatchEvent(new Event("pywebviewready"));
        }""")
        sync_api.expect(pagina.locator(voce)).to_be_visible()
        browser.close()
