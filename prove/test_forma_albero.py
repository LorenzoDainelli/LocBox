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


def test_il_tasto_copia_la_forma(cliente_pieno, navigatore):  # noqa: F811
    letti = {}

    def leggi(pagina):
        tasto = pagina.locator("#albero-tecnici")
        tasto.wait_for(state="visible")
        letti["tagliati"] = pagina.evaluate(
            "[...document.querySelectorAll('.mappa-testa > *')].filter((x) => x.offsetWidth && "
            "(x.getBoundingClientRect().right > innerWidth || x.scrollWidth > x.clientWidth + 1))"
            ".map((x) => x.id || x.className)")
        letti["alti"] = pagina.evaluate("document.querySelector('.mappa-testa').offsetHeight")
        if os.environ.get("FOTO_ALBERO"):
            pagina.screenshot(path=os.environ["FOTO_ALBERO"])
        tasto.click()
        pagina.locator(".mappa-tecnici .tecnici-riserva").wait_for()
        letti["a_mano"] = pagina.inner_text(".mappa-tecnici .tecnici-testo")
        if os.environ.get("FOTO_ALBERO"):
            pagina.screenshot(path=os.environ["FOTO_ALBERO"] + ".2.png")
        pagina.evaluate("""() => Object.defineProperty(navigator, "clipboard", {
            value: { writeText: async (testo) => { window.copiato = testo; } } })""")
        tasto.click()
        pagina.locator("#albero-tecnici.copiati").wait_for()
        letti["copiato"] = pagina.evaluate("window.copiato")
        letti["detto"] = pagina.inner_text(".mappa-tecnici [role=status]")
        pagina.click("#scheda-persone")
        letti["altrove"] = tasto.is_visible()

    assert _guarda(navigatore, cliente_pieno, "/officina?albero=1", leggi) == []
    assert letti["copiato"].startswith("albero dei nodi · solo la forma\nnodi: ")
    assert letti["a_mano"].strip() == letti["copiato"].strip()
    assert letti["detto"] == "Copiati!" and not letti["altrove"]
    assert letti["tagliati"] == [] and letti["alti"] < 70, letti
