from __future__ import annotations

import pytest

from officina.modello import nodi
from prove.test_luoghi_nel_browser import apri, prepara
from prove.test_web import cliente  # noqa: F401


@pytest.fixture
def aperta(cliente, archivio_pieno):  # noqa: F811
    prepara(archivio_pieno)
    with archivio_pieno.scrittura() as connessione:
        nodo = nodi.crea(connessione, "nodo_a", None)
        scatto = connessione.execute(
            "SELECT id FROM scatti WHERE fuori_archivio = 0 ORDER BY id LIMIT 1").fetchone()[0]
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    yield cliente, pagina, errori, nodo, scatto
    browser.close()
    gestore.stop()


def _quante(archivio, domanda, *valori):
    with archivio.lettura() as connessione:
        return connessione.execute(domanda, valori).fetchone()[0]


def test_ctrl_z_e_ctrl_y_in_etichetta(aperta, archivio_pieno):
    manda, pagina, errori, nodo, scatto = aperta
    domanda = "SELECT count(*) FROM etichette WHERE nodo_id = ?"
    pagina.goto(f"http://prova/officina?scatto={scatto}", wait_until="load")
    pagina.wait_for_selector("#media")
    manda.post("/api/etichetta", data={"scatto_id": scatto, "nodo_id": nodo})
    for tasto, quante in (("Control+z", 0), ("Control+y", 1), ("Control+z", 0),
                          ("Control+Shift+Z", 1)):
        strada = "**/api/annulla" if tasto == "Control+z" else "**/api/rifai"
        with pagina.expect_response(strada) as arrivata:
            pagina.keyboard.press(tasto)
        assert arrivata.value.json()["fatto"]
        assert _quante(archivio_pieno, domanda, nodo) == quante
        pagina.locator(".et-avviso", has_text="Rifatto" if quante else "Annullato").wait_for()
    assert not errori


def test_ctrl_z_in_galleria_ma_non_mentre_si_scrive(aperta, archivio_pieno):
    manda, pagina, errori, _nodo, scatto = aperta
    domanda = "SELECT cuore FROM scatti WHERE id = ?"
    manda.post("/scatti/in-blocco", json={"scatti": [scatto], "azione": "cuore"})
    pagina.goto("http://prova/", wait_until="load")
    pagina.wait_for_selector(".scheda")
    pagina.locator("header.alta input[type=search]").focus()
    pagina.keyboard.press("Control+z")
    pagina.wait_for_timeout(200)
    assert _quante(archivio_pieno, domanda, scatto) == 1
    pagina.evaluate("() => document.activeElement.blur()")
    pagina.keyboard.press("Control+z")
    pagina.locator("#disfa-detto", has_text="Annullato").wait_for()
    assert _quante(archivio_pieno, domanda, scatto) == 0
    pagina.wait_for_load_state("load")
    pagina.keyboard.press("Control+y")
    pagina.locator("#disfa-detto", has_text="Rifatto").wait_for()
    assert _quante(archivio_pieno, domanda, scatto) == 1
    assert not errori


def test_ctrl_z_in_luoghi(aperta, archivio_pieno):
    manda, pagina, errori, _nodo, _scatto = aperta
    pagina.goto("http://prova/luoghi", wait_until="load")
    manda.post("/api/luoghi/crea", data={"nome": "luogo_n"})
    pagina.keyboard.press("Control+z")
    pagina.locator("#disfa-detto", has_text="Annullato").wait_for()
    assert not _quante(archivio_pieno, "SELECT count(*) FROM posti WHERE nome = 'luogo_n'")
    assert not errori
