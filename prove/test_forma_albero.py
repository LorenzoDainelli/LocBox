from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from officina.modello import forma_albero, frasi, nodi
from prove.test_pagine_nel_browser import _guarda, navigatore  # noqa: F401
from prove.test_pagine_nel_browser import cliente as cliente_pieno  # noqa: F401

NOMI = ("Segreto Uno", "Zia Pina", "1.2.3 villa", "è un nome\na capo", "42")


@pytest.fixture
def cliente(archivio):
    from officina.web.server import app

    return TestClient(app, client=("127.0.0.1", 51000))


def _pianta(c, nomi):
    radice = nodi.crea(c, nomi[0], None)
    piccolo = nodi.crea(c, nomi[1], radice)
    grande = nodi.crea(c, nomi[2], radice)
    unico = nodi.crea(c, nomi[3], grande)
    nodi.crea(c, nomi[4], unico)
    return radice, piccolo, grande


def test_la_forma_dice_i_figli_e_mai_un_nome(archivio, cliente):
    with archivio.scrittura() as c:
        radice, _, _ = _pianta(c, NOMI)
        frasi.aggiungi(c, radice, "una frase privata")
    testo = cliente.get("/api/albero/forma").json()["testo"]
    assert testo.split("\n")[1:3] == [
        "nodi: 5 · livelli: 4 · di primo livello: 1", "nodi per livello: 1 · 2 · 1 · 1"]
    assert testo.split("\n")[6:] == [
        "1 · 2 figli", "  1.1 · 1 figlio", "    1.1.1 · 1 figlio",
        "      1.1.1.1 · senza figli", "  1.2 · senza figli"]
    for vietato in ("Segreto", "Pina", "villa", "è un", "a capo", "42", "privata"):
        assert vietato not in testo


def test_nomi_diversi_danno_lo_stesso_identico_testo(archivio):
    with archivio.scrittura() as c:
        radice, _, _ = _pianta(c, NOMI)
        prima = forma_albero.resoconto(c)
        for i, riga in enumerate(nodi.elenco(c)):
            nodi.rinomina(c, riga["id"], f"{chr(122 - i)} altro")
        assert forma_albero.resoconto(c) == prima
        assert nodi.per_id(c, radice)["nome"].endswith("altro")


def test_gli_archiviati_si_contano_a_parte_e_l_albero_vuoto_non_si_rompe(archivio):
    with archivio.scrittura() as c:
        assert "nodi: 0 · livelli: 0" in forma_albero.resoconto(c)
        _, piccolo, _ = _pianta(c, NOMI)
        nodi.cambia_stato(c, piccolo, "congelato")
        testo = forma_albero.resoconto(c)
    assert "nodi: 4 ·" in testo and "archiviati, non contati: 1" in testo


def test_il_tasto_impostazioni_col_destro_copia_la_forma(cliente_pieno, navigatore):  # noqa: F811
    letti = {}

    def leggi(pagina):
        pagina.locator(".mappa-nuova .an-testa").wait_for()
        tasto = pagina.locator('header.alta a[href="/impostazioni"]')
        letti["tagliati"] = pagina.evaluate(
            "[...document.querySelectorAll('.mappa-testa > *')].filter((x) => x.offsetWidth && "
            "(x.getBoundingClientRect().right > innerWidth || x.scrollWidth > x.clientWidth + 1))"
            ".map((x) => x.id || x.className)")
        letti["alti"] = pagina.evaluate("document.querySelector('.mappa-testa').offsetHeight")
        tasto.click(button="right")
        letti["a_mano"] = pagina.inner_text("#tecnici-a-mano .tecnici-testo")
        letti["si_legge"] = pagina.evaluate("""() => { const r = document.getElementById("tecnici-a-mano").getBoundingClientRect();
            return document.elementFromPoint(r.left + r.width / 2, r.top + 12).closest("#tecnici-a-mano") !== null; }""")
        pagina.keyboard.press("Escape")
        pagina.evaluate("""() => Object.defineProperty(navigator, "clipboard", {
            value: { writeText: async (testo) => { window.copiato = testo; } } })""")
        tasto.click(button="right")
        pagina.wait_for_function("() => window.copiato")
        letti["copiato"] = pagina.evaluate("window.copiato")
        letti["tasti"] = pagina.get_by_text("Dettagli tecnici", exact=True).count()

    assert _guarda(navigatore, cliente_pieno, "/?albero=1", leggi) == []
    for testo in (letti["copiato"], letti["a_mano"]):
        assert "albero dei nodi · solo la forma" in testo and "nodi: " in testo
    assert letti["tasti"] == 0 and letti["si_legge"]
    assert letti["tagliati"] == [] and letti["alti"] < 70, letti


def test_sopra_l_albero_resta_il_menu_per_cambiare_pagina(cliente_pieno, navigatore):  # noqa: F811
    letti = {}

    def leggi(pagina):
        pagina.locator(".mappa-nuova .an-testa").wait_for()
        pagina.wait_for_timeout(500)
        letti["nome"] = pagina.inner_text("#al-lancia")
        nome, primo = pagina.locator("#al-lancia").bounding_box(), pagina.locator("#scheda-cose").bounding_box()
        letti["accanto"] = primo["x"] >= nome["x"] + nome["width"]
        ultimo, cerca = pagina.locator("#nuovo-nodo").bounding_box(), pagina.locator("#apri-lente").bounding_box()
        letti["prima_di_cerca"] = ultimo["x"] + ultimo["width"] <= cerca["x"]
        if os.environ.get("FOTO_ALBERO"):
            pagina.screenshot(path=os.environ["FOTO_ALBERO"])
        pagina.locator("#scheda-luoghi").click()
        letti["scheda"] = pagina.locator("#scheda-luoghi").get_attribute("aria-selected")
        pagina.locator("#al-lancia").click()
        pagina.wait_for_timeout(400)
        if os.environ.get("FOTO_ALBERO"):
            pagina.screenshot(path=os.environ["FOTO_ALBERO"] + "2.png")
        letti["accese"] = pagina.locator("#al-tutto .al-v.qui .al-n").all_inner_texts()
        pagina.keyboard.press("Escape")
        letti["ancora"] = pagina.locator("#velo-albero").is_visible()
        pagina.wait_for_timeout(300)
        pagina.locator("#al-lancia").click()
        pagina.locator('.al-v[href="/persone"]').click()
        pagina.wait_for_url("**/persone")
        pagina.wait_for_timeout(900)
        letti["dopo"] = pagina.inner_text("#al-lancia")

    assert _guarda(navigatore, cliente_pieno, "/?albero=1", leggi) == []
    assert letti == {"nome": "Albero dei nodi", "accanto": True, "prima_di_cerca": True, "scheda": "true",
                     "ancora": True, "accese": ["Albero dei nodi"], "dopo": "Persone"}
