from __future__ import annotations

import re

import pytest

from officina.archivio.database import uno
from officina.modello import copertine, etichette, nodi

from .test_barra_alta_nel_browser import accendi
from .test_luoghi_nel_browser import apri
from .test_web import cliente as cliente_web  # noqa: F401

PAGINE = ("_navigazione.html", "_albero.html")
FORMA = [[[[[[0] * 6], [[0] * 5], [[0] * 5], [[0] * 4], [[0] * 4]], [[[0] * 3], [[0] * 4], 0],
           [[0] * 8, 0, 0], 0], [0]], [0, 0]]


@pytest.fixture
def nuovo(monkeypatch):
    yield from accendi(monkeypatch, *PAGINE)


@pytest.fixture
def bosco(archivio_pieno):
    c = archivio_pieno.connessione
    foglie = []

    def pianta(rami, padre, strada):
        for k, ramo in enumerate(rami):
            mio = nodi.crea(c, f"Ramo {strada}{k + 1}", padre)
            if ramo:
                pianta(ramo, mio, f"{strada}{k + 1}.")
            else:
                foglie.append(mio)

    pianta([FORMA, 0, 0], None, "")
    scatti = [r[0] for r in c.execute("SELECT id FROM scatti ORDER BY id")]
    for k, scatto in enumerate(scatti):
        etichette.metti(c, scatto, foglie[k * 3 % len(foglie)])
    c.commit()
    return foglie


def _aperto(pagina, scheda="cose"):
    pagina.goto("http://prova/")
    pagina.evaluate("s => import('/statici/js/albero_sopra.js').then(m => m.apri_albero(s))", scheda)
    pagina.locator(".an-sat.tutto:visible").wait_for()
    pagina.wait_for_timeout(900)


def test_le_copertine_salgono_fino_in_cima(archivio_pieno, bosco):
    c = archivio_pieno.connessione
    tutte = copertine.dei_nodi(c, "cose")
    radice = uno(c, "SELECT id FROM nodi WHERE nome = 'Ramo 1'")["id"]
    assert tutte[radice] in tutte.values() and len(tutte) > 10
    c.execute("UPDATE scatti SET evidenziato = 1")
    assert not copertine.dei_nodi(c, "cose")
    c.rollback()


def test_le_copertine_arrivano_dalla_strada(cliente_web, archivio_pieno, bosco):
    assert cliente_web.get("/api/albero/copertine").json()
    assert cliente_web.get("/api/albero/copertine?genere=luoghi").json() == {}
    assert cliente_web.get("/api/albero/copertine?genere=boh").json() == {}


def test_ha_tutti_gli_agganci_della_vecchia():
    from officina.web.aspetto_nuovo import CARTELLA as cartella

    vecchia = (cartella / "_albero.html").read_text("utf-8")
    nuova = (cartella / "nuovo" / "_albero.html").read_text("utf-8")
    testa = vecchia[vecchia.index("{% block testa %}"):vecchia.index("{% endblock %}\n\n")]
    persi = set(re.findall(r'\bid="([^"{]+)"', testa)) - set(re.findall(r'\bid="([^"{]+)"', nuova))
    assert persi == {"albero-tecnici"}, persi


def test_si_scende_si_sale_e_si_apre_tutto(archivio_pieno, bosco, nuovo):
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        _aperto(pagina)
        assert pagina.locator(".an-sat.figlio").count() == 3
        pagina.locator('.an-sat.figlio[aria-label^="Ramo 1,"]').click()
        pagina.wait_for_selector(".an-scelto #pannello h2")
        pagina.wait_for_timeout(700)
        assert pagina.locator(".an-sat.centro > b").inner_text() == "Ramo 1"
        for e in pagina.locator(".an-sat").all():
            r = e.bounding_box()
            assert r["x"] >= 0 and r["x"] + r["width"] <= 1440 - 360 and r["y"] >= 60, r
        pagina.locator('.an-sat.figlio[aria-label^="Ramo 1.1,"]').click()
        pagina.wait_for_timeout(700)
        assert pagina.locator(".an-sat.centro > b").inner_text() == "Ramo 1.1"
        pagina.locator(".an-strada button").first.click()
        pagina.wait_for_timeout(700)
        assert pagina.locator(".an-scelto").count() == 0
        pagina.locator(".an-sat.tutto").click()
        pagina.wait_for_timeout(1300)
        assert pagina.locator(".an-sat:is(.ramo, .fusto)").count() == len(archivio_pieno.connessione.execute("SELECT id FROM nodi").fetchall())
        scritte = [e.bounding_box() for e in pagina.locator(".an-sat.ramo > b").all()]
        for k, a in enumerate(scritte):
            for b in scritte[k + 1:]:
                assert not (a["x"] < b["x"] + b["width"] - 1 and b["x"] < a["x"] + a["width"] - 1
                            and a["y"] < b["y"] + b["height"] - 3 and b["y"] < a["y"] + a["height"] - 3), (a, b)
        foglie = pagina.locator(".an-sat.livello2").evaluate_all("l => l.map(e => { const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })")
        assert len(foglie) >= 33
        vicine = [abs(a[1] - b[1]) for i, a in enumerate(foglie) for b in foglie[i + 1:] if abs(a[0] - b[0]) < 2]
        assert min(vicine) >= 29, min(vicine)
        for e in pagina.locator(".an-sat:is(.ramo, .fusto)").all():
            r = e.bounding_box()
            assert r["x"] >= 0 and r["x"] + r["width"] <= 1440 and r["y"] >= 60 and r["y"] + r["height"] <= 810, r
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


def test_si_trascina_con_la_conferma_e_si_annulla(archivio_pieno, bosco, nuovo):
    c = archivio_pieno.connessione
    due, tre = (uno(c, "SELECT id FROM nodi WHERE nome = ?", n)["id"] for n in ("Ramo 2", "Ramo 3"))

    def padre():
        return uno(c, "SELECT genitore_id AS g FROM nodi WHERE id = ?", due)["g"]

    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        _aperto(pagina)
        da = pagina.locator(f'.an-sat[data-sat="{due}"]').bounding_box()
        al = pagina.locator(f'.an-sat[data-sat="{tre}"]').bounding_box()
        pagina.mouse.move(da["x"] + 40, da["y"] + 40)
        pagina.mouse.down()
        pagina.mouse.move(700, 300, steps=4)
        pagina.mouse.move(al["x"] + 40, al["y"] + 40, steps=4)
        assert pagina.locator(".an-sat.qui").count() == 1
        pagina.mouse.up()
        pagina.locator("#conferma-si").click()
        pagina.wait_for_timeout(900)
        assert padre() == tre
        pagina.keyboard.press("Control+z")
        pagina.wait_for_timeout(700)
        assert padre() is None
        pagina.locator("#mappa-cose .an-lascia").click()
        pagina.locator(".an-sat.piu").click()
        pagina.locator("dialog.finestrina input").fill("Nodo finto")
        pagina.keyboard.press("Enter")
        pagina.wait_for_selector('.an-sat[aria-label^="Nodo finto"]')
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


def test_rami_e_originale_restano(archivio_pieno, bosco, nuovo):
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        for vista in ("rami", "originale"):
            pagina.goto("http://prova/")
            pagina.evaluate("v => localStorage.setItem('albero.vista', v)", vista)
            pagina.evaluate("import('/statici/js/albero_sopra.js').then(m => m.apri_albero())")
            pagina.wait_for_selector("#albero-mondo .nodo")
            pagina.wait_for_timeout(500)
            assert pagina.locator(".an-sat").count() == 0
            assert (pagina.locator("#albero-mondo .an-foto").count() > 0) == (vista == "rami")
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


def test_la_scheda_del_nodo(archivio_pieno, bosco, nuovo):
    c = archivio_pieno.connessione
    c.execute("UPDATE scatti SET evidenziato = 0")
    c.commit()
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        _aperto(pagina)
        pagina.locator('.an-sat.figlio[aria-label^="Ramo 1,"]').click()
        scheda = pagina.locator("#pannello")
        scheda.locator('[data-nuova="0"]').wait_for()
        pagina.wait_for_timeout(700)
        assert scheda.locator(".as-copertina img").count() == 5
        assert scheda.locator(".as-tasti a").evaluate_all("l => l.map(a => a.textContent.trim())") == ["Etichetta scatti", "Galleria"]
        scheda.locator('[popovertarget="as-menu"]').click()
        assert scheda.locator("#as-menu .ga-voce").count() == 8
        pagina.keyboard.press("Escape")
        assert not scheda.locator("#as-menu").is_visible() and scheda.locator("h2").is_visible()
        scheda.locator('[data-nuova="0"]').fill("Una frase")
        pagina.keyboard.press("Enter")
        scheda.locator(".as-frasi p").wait_for()
        pagina.wait_for_function("() => document.activeElement?.dataset.nuova === '0'")
        scheda.locator(".as-volte .as-int").click()
        scheda.locator("[data-volte]").first.wait_for()
        scheda.locator('[data-fa="scegline-uno"]').click()
        scheda.locator('[data-fa="scegline-uno"][aria-checked="true"]').wait_for()
        riga = uno(c, "SELECT scegline_uno, conta_le_volte FROM nodi WHERE nome = 'Ramo 1'")
        assert riga["scegline_uno"] and riga["conta_le_volte"]
        scheda.locator('[popovertarget="as-menu"]').click()
        scheda.locator('[data-fa="sposta-solo"]').click()
        pagina.locator("#cerca-mappa").fill("Ramo 2")
        pagina.keyboard.press("Enter")
        assert "lascia indietro" in pagina.locator("#testo-figli").inner_text()
        pagina.locator("#conferma-no").click()
        scheda.locator(".as-cammino button").first.click()
        pagina.wait_for_timeout(600)
        assert pagina.locator(".an-scelto").count() == 0 and pagina.locator(".an-sat.tutto").count() == 1
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()


def test_la_scheda_di_un_luogo_e_di_un_oggetto(archivio_pieno, nuovo):
    from officina.modello import posti
    from officina.web.strade.albero import _crea_oggetto

    c = archivio_pieno.connessione
    posti.crea(c, "Luogo finto")
    _crea_oggetto(c, "Oggetto finto", "phone", None)
    c.commit()
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        for scheda, tasti in (("luoghi", ["Vedi sulla mappa", "Galleria"]), ("oggetti", ["Cambia le parole", "Galleria"])):
            _aperto(pagina, scheda)
            pagina.locator(".an-sat.figlio:visible").first.click()
            corpo = pagina.locator(".as-corpo:visible")
            corpo.wait_for()
            assert corpo.locator(".as-tasti > *").evaluate_all("l => l.map(a => a.textContent.trim())") == tasti
            pagina.locator(".as-corpo:visible .an-lascia").click()
            pagina.wait_for_timeout(500)
            assert pagina.locator(".as-corpo:visible").count() == 0
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()
