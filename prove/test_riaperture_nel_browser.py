from __future__ import annotations

import pytest

from officina.doppioni import decisioni
from officina.modello import telefoni
from prove.conftest import tutto_pronto_per_il_telefono
from prove.test_doppioni import _una_coppia
from prove.test_luoghi_nel_browser import apri, prepara

sync_api = pytest.importorskip("playwright.sync_api")

CON_LA_FOTO = "document.querySelectorAll('.ms-tessera img.ms-foto[src]').length > 0"


def test_gli_scatti_del_pacchetto_si_vedono_anche_la_seconda_volta(archivio_pieno):
    tutto_pronto_per_il_telefono(archivio_pieno)
    with archivio_pieno.scrittura() as connessione:
        numero = telefoni.crea(connessione, "iPhone", "ios")
        telefoni.dichiara_spazio(connessione, numero, 50_000_000_000)
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 900)
    try:
        pagina.goto(f"http://prova/fuori?telefono={numero}")
        for _ in range(2):
            pagina.click("#mostra-scatti")
            pagina.wait_for_selector(".ms-tessera")
            pagina.wait_for_function(CON_LA_FOTO, timeout=6000)
            pagina.keyboard.press("Escape")
            pagina.wait_for_selector(".ms-tessera", state="detached")
        assert errori == []
    finally:
        browser.close()
        gestore.stop()


def test_i_doppioni_si_aprono_su_un_gruppo_senza_errori(archivio):
    gruppo, _, _ = _una_coppia(archivio)
    gestore, browser, pagina, errori = apri(archivio, 1440, 900)
    guasti = []
    pagina.on("pageerror", lambda errore: guasti.append(str(errore)))
    try:
        pagina.goto(f"http://prova/doppioni?gruppo={gruppo['firma']}")
        pagina.wait_for_selector(f'[data-firma="{gruppo["firma"]}"]')
        pagina.wait_for_timeout(300)
        assert guasti == []
        with archivio.lettura() as connessione:
            assert len(decisioni.da_decidere(connessione)) == 1
    finally:
        browser.close()
        gestore.stop()


def test_il_pannello_di_un_luogo_mostra_la_sua_stanza(archivio_pieno):
    posti = prepara(archivio_pieno)
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 900)
    try:
        pagina.add_init_script("localStorage.setItem('albero.vista', 'originale')")
        pagina.goto("http://prova/officina?albero=1")
        pagina.get_by_role("tab", name="Luoghi").click()
        pagina.locator(f'#luoghi-albero-mondo .nodo[data-nodo="{posti["cucina"]}"]').first.click(timeout=8000)
        pagina.wait_for_selector(".pn-stanza", timeout=8000)
        assert pagina.locator(".pn-stanza").count() == 1
    finally:
        browser.close()
        gestore.stop()


def test_la_linguetta_cliccata_mentre_l_albero_si_apre_non_si_perde(archivio_pieno):
    prepara(archivio_pieno)
    gestore, browser, pagina, _ = apri(archivio_pieno, 1440, 900)
    ferme = []
    try:
        pagina.route("**/statici/js/mappa_persone.js*", lambda strada: ferme.append(strada))
        pagina.goto("http://prova/officina?albero=1")
        pagina.wait_for_function("() => document.getElementById('scheda-luoghi')")
        pagina.evaluate("() => document.getElementById('scheda-luoghi').click()")
        pagina.wait_for_timeout(300)
        pagina.unroute("**/statici/js/mappa_persone.js*")
        while not ferme:
            pagina.wait_for_timeout(50)
        ferme[0].fallback()
        pagina.wait_for_selector("#luoghi-mappa-luoghi", state="visible", timeout=8000)
        assert pagina.get_attribute("#scheda-luoghi", "aria-selected") == "true"
        assert not pagina.is_visible("#mappa-cose")
    finally:
        browser.close()
        gestore.stop()


def test_invio_su_annulla_non_cancella_niente(archivio):
    gestore, browser, pagina, _ = apri(archivio, 1440, 900)
    mandate = []
    pagina.on("request", lambda richiesta: mandate.append(richiesta.url) if richiesta.method == "POST" else None)
    try:
        pagina.goto("http://prova/impostazioni")
        tasto = pagina.locator("[data-pericolo]").first
        tasto.evaluate("t => t.click()")
        parola = pagina.get_attribute("#parola-chiave", "placeholder")
        pagina.fill("#parola-chiave", parola)
        pagina.focus("#lascia")
        mandate.clear()
        pagina.keyboard.press("Enter")
        pagina.wait_for_selector("#parola-chiave", state="detached")
        pagina.wait_for_timeout(300)
        assert mandate == []
    finally:
        browser.close()
        gestore.stop()
