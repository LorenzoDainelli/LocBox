from __future__ import annotations

from collections import defaultdict

import pytest

from officina.web.strade import base
from prove.test_luoghi_nel_browser import apri, prepara

from .test_web import cliente as cliente_web  # noqa: F401

PAGINE = ("/", "/persone", "/luoghi", "/sistemare", "/importazione",
          "/miglioramento", "/fuori", "/impostazioni", "/banco-prove", "/intelligenza")


def accendi(monkeypatch, *nomi):
    nuove = frozenset(nomi)
    ambiente = base.pagine.env
    monkeypatch.setattr(ambiente.loader, "nuove", nuove)
    monkeypatch.setitem(ambiente.globals, "nuova", nuove.__contains__)
    ambiente.cache.clear()
    yield
    ambiente.cache.clear()


@pytest.fixture
def barra_nuova(monkeypatch):
    yield from accendi(monkeypatch, "_navigazione.html")


@pytest.fixture
def aperta(archivio_pieno, barra_nuova):
    prepara(archivio_pieno)
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 900)
    yield pagina, errori
    browser.close()
    gestore.stop()


def test_la_barra_in_alto_sta_su_ogni_pagina(aperta):
    pagina, errori = aperta
    for indirizzo in PAGINE:
        risposta = pagina.goto(f"http://prova{indirizzo}", wait_until="load")
        assert risposta.status == 200, indirizzo
        assert pagina.locator("header.alta").count() == 1, indirizzo
        assert pagina.locator(".nav-a").count() == 0, indirizzo
        misure = pagina.evaluate("""() => {
            const c = document.querySelector('#contenuto').getBoundingClientRect();
            return [document.documentElement.scrollWidth, innerWidth, Math.round(c.left), Math.round(c.top)];
        }""")
        assert misure[0] <= misure[1], indirizzo
        assert misure[2:] == [0, 60], indirizzo
    assert not errori


def test_il_menu_si_usa_con_mouse_e_tastiera(aperta):
    pagina, errori = aperta
    pagina.goto("http://prova/persone")
    lancia, tutto = pagina.locator("#al-lancia"), pagina.locator("#al-tutto")
    assert "Persone" in lancia.inner_text()
    pagina.keyboard.press("m")
    assert tutto.is_visible()
    assert pagina.evaluate("document.activeElement.textContent.trim()").startswith("Persone")
    pagina.keyboard.type("lu")
    assert pagina.evaluate("document.activeElement.textContent.trim()").startswith("Luoghi")
    pagina.keyboard.press("ArrowUp")
    assert pagina.evaluate("document.activeElement.textContent.trim()").startswith("Persone")
    pagina.keyboard.press("Escape")
    tutto.wait_for(state="hidden")
    assert pagina.evaluate("document.activeElement.id") == "al-lancia"
    lancia.click()
    pagina.locator('.al-v[href="/luoghi"]').click()
    pagina.wait_for_url("**/luoghi")
    assert not errori


def test_l_anello_racconta_i_lavori(aperta):
    pagina, errori = aperta
    lavori = [{"nome": "Prova sul video", "dove": "/prova-sul-video", "percento": 40, "detto": "2 di 3"},
              {"nome": "Miglioramento", "dove": "/miglioramento", "percento": 0, "aspetta": True,
               "detto": "in fila per la scheda video"}]
    pagina.route("**/api/in-corso", lambda rotta: rotta.fulfill(json={"lavori": lavori}))
    pagina.goto("http://prova/persone")
    giro = pagina.locator(".al-giro")
    giro.wait_for(state="visible")
    assert giro.inner_text() == "40%"
    giro.click()
    elenco = pagina.locator("#al-lavori-elenco").inner_text()
    assert "40% · 2 di 3" in elenco and "in fila per la scheda video" in elenco and "0% ·" not in elenco.replace("40% ·", "")
    pagina.keyboard.press("Escape")
    assert pagina.locator("#al-lavori-elenco").is_hidden()
    del lavori[1]
    pagina.reload()
    giro.wait_for(state="visible")
    giro.click()
    pagina.wait_for_url("**/prova-sul-video")
    assert not errori


def test_ogni_stanza_del_programma_si_raggiunge_dalla_barra(aperta):
    pagina, _ = aperta
    pagina.goto("http://prova/persone")
    dalla_barra = set(pagina.evaluate("[...document.querySelectorAll('.alta a, #al-tutto a')].map(a => a.getAttribute('href'))"))
    stanze = {s["dove"] for sezione in base.barra_di_navigazione("persone", 1, defaultdict(int)) for s in sezione["stanze"]}
    assert stanze <= dalla_barra


def test_ogni_pagina_ha_una_barra_sola(cliente_web):  # noqa: F811
    for dove in ("/", "/persone", "/luoghi", "/stato", "/impostazioni", "/sistemare"):
        testo = cliente_web.get(dove).text
        assert testo.count('class="alta"') == 1, dove
        assert 'class="nav-a"' not in testo, dove
