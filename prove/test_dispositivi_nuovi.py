from __future__ import annotations

import pytest

from prove.test_barra_alta_nel_browser import accendi
from prove.test_luoghi_nel_browser import apri


@pytest.fixture
def nuova(monkeypatch):
    yield from accendi(monkeypatch, "_navigazione.html", "fuori.html", "importazione.html", "_ag_importazione.html")


@pytest.fixture
def pagina(archivio_pieno, nuova, tmp_path):
    giro, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    pagina.goto("http://prova/fuori")
    pagina.locator('[data-apri-finestra="aggiungi"]:visible').first.click()
    pagina.locator("dialog[open] input[name=nome]").first.fill("iPhone")
    pagina.locator("dialog[open] button[type=submit]").first.click()
    pagina.locator(".nd-elimina").wait_for()
    with archivio_pieno.scrittura() as connessione:
        connessione.execute("UPDATE telefoni SET cartella = ?", (str(tmp_path),))
    yield pagina
    browser.close()
    giro.stop()
    assert not errori


def test_il_telefono_ha_la_sua_scheda_e_il_peso_grande_segue_quello_vero(pagina):
    pagina.goto("http://prova/fuori")
    assert pagina.locator(".nd-barra [aria-current=page]").inner_text() == "iPhone"
    assert pagina.locator("#tasto-cavo").is_visible()
    pagina.evaluate("document.getElementById('peso-totale').textContent = '9,9 GB'")
    pagina.wait_for_timeout(50)
    assert pagina.locator(".nd-peso").inner_text() == "9,9 GB"


def test_elimina_chiede_il_nome_prima_di_farlo(pagina):
    pagina.goto("http://prova/fuori")
    pagina.locator(".nd-elimina").click()
    finestra = pagina.locator("dialog[open]")
    assert finestra.locator("[data-elimina]").is_disabled()
    finestra.locator("[data-conferma]").fill("iPhone")
    assert finestra.locator("[data-elimina]").is_enabled()


def test_portatile_e_altro_computer_si_aprono_dalla_barra(pagina):
    pagina.locator(".nd-barra a", has_text="Portatile").click()
    pagina.locator(".nd-schermo.portatile").wait_for()
    pagina.locator(".nd-barra a", has_text="Altro computer").click()
    pagina.locator(".nd-schermo.di-la").wait_for()


def test_le_importazioni_di_prima_stanno_nel_pannello(pagina):
    pagina.goto("http://prova/importazione")
    assert not pagina.locator("#storico").is_visible()
    pagina.locator(".an-prima").click()
    assert pagina.locator("#storico").is_visible()
    assert pagina.locator(".an-ventaglio img").count() == 5 or pagina.locator(".pagina-aggiungi[data-momento=finita]").count()
