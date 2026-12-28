from __future__ import annotations

from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from officina.programma import finestre, pagine  # noqa: E402


@pytest.fixture(scope="module")
def navigatore():
    with sync_api.sync_playwright() as p:
        pronto = Path("/opt/pw-browsers/chromium")
        try:
            browser = p.chromium.launch(executable_path=str(pronto) if pronto.exists() else None)
        except sync_api.Error as guasto:
            pytest.skip(f"niente browser: {guasto}")
        yield browser
        browser.close()


def _apri(navigatore, html: str, fermo: bool = False):
    pagina = navigatore.new_page(viewport={"width": 1320, "height": 860},
                                 reduced_motion="reduce" if fermo else "no-preference")
    errori: list[str] = []
    pagina.on("pageerror", lambda e: errori.append(str(e)))
    pagina.route("http://attesa/", lambda r: r.fulfill(body=html, content_type="text/html"))
    pagina.goto("http://attesa/")
    return pagina, errori


def _fino_a(pagina, condizione: str) -> None:
    pagina.wait_for_function(f"() => {condizione}", timeout=20_000)


def _umore(pagina) -> str:
    return pagina.evaluate("window.fotina.umore()")


def _corpo(pagina) -> str:
    return pagina.evaluate("document.querySelector('.fv-corpo').getAttribute('transform')")


@pytest.mark.parametrize("modo,prima,resta", [("sveglia", "assonnata", ""), ("addormenta", "", "")])
def test_l_ingresso_e_breve_e_poi_resta_finche_il_lavoro_non_finisce(navigatore, modo, prima, resta):
    html = pagine.attesa("Prova", passi=["Uno", "Due"], fotina=modo)
    pagina, errori = _apri(navigatore, html)
    assert _umore(pagina) == prima
    pagina.wait_for_timeout(1300)
    assert _umore(pagina) == resta
    pagina.wait_for_timeout(3000)
    assert pagina.evaluate("!document.querySelector('.av').classList.contains('esce')")
    opacita = pagina.evaluate("getComputedStyle(document.querySelector('.av')).opacity")
    assert float(opacita) > 0.99
    assert errori == []
    pagina.close()


def test_il_gesto_si_ripete_mentre_aspetta(navigatore):
    pagina, errori = _apri(navigatore, pagine.attesa("Prova", passi=["Uno"]))
    visti = set()
    for _ in range(70):
        pagina.wait_for_timeout(100)
        visti.add(_corpo(pagina))
    assert len(visti) > 40
    assert errori == []
    pagina.close()


@pytest.mark.parametrize("modo", ["sveglia", "addormenta"])
def test_tutti_i_passi_fatti_non_basta_a_uscire_ci_vuole_finisci(navigatore, modo):
    pagina, errori = _apri(navigatore, pagine.attesa("Prova", passi=["Uno", "Due"], fotina=modo))
    pagina.wait_for_timeout(200)
    pagina.evaluate("window.segna(2)")
    pagina.wait_for_timeout(1200)
    stile = "getComputedStyle(document.querySelector('.av')).opacity"
    assert float(pagina.evaluate(stile)) > 0.99
    assert pagina.evaluate("window.finisci()") is True
    pagina.wait_for_timeout(finestre.DURATA_DELL_USCITA * 1000)
    _fino_a(pagina, f"parseFloat({stile}) < 0.05")
    assert errori == []
    pagina.close()


def test_l_uscita_parte_anche_a_meta_dell_ingresso(navigatore):
    pagina, errori = _apri(navigatore, pagine.attesa("Prova", passi=["Uno"]))
    pagina.evaluate("window.finisci()")
    assert _umore(pagina) == "felice"
    pagina.wait_for_timeout(1300)
    assert _umore(pagina) == "felice"
    assert errori == []
    pagina.close()


def test_chiudendo_fotina_si_addormenta_un_passo_alla_volta(navigatore):
    pagina, errori = _apri(navigatore, pagine.attesa("Prova", passi=["Uno", "Due", "Tre"], fotina="addormenta"))
    pagina.evaluate("window.segna(1)")
    assert _umore(pagina) == ""
    assert pagina.evaluate("[...document.querySelectorAll('#passi li')].map(x => x.className)") == ["fatto", "adesso", ""]
    pagina.evaluate("window.segna(2)")
    assert _umore(pagina) == "assonnata"
    pagina.evaluate("window.finisci()")
    assert _umore(pagina) == "sonno"
    assert errori == []
    pagina.close()


def test_il_fisso_si_aggiorna_segue_i_passi_e_poi_torna_alla_pagina(navigatore):
    pagina = navigatore.new_page(viewport={"width": 1320, "height": 860})
    errori: list[str] = []
    pagina.on("pageerror", lambda e: errori.append(str(e)))
    stati = [{"passi": ["Uno", "Due"], "fatti": 0, "avviso": False, "scelta": False},
             {"passi": ["Uno", "Due"], "fatti": 1, "avviso": True, "scelta": False},
             {"passi": ["Uno", "Due"], "fatti": 2, "vai": "/tornato"}]
    pagina.route("http://ponte/", lambda r: r.fulfill(body=pagine.fisso_si_aggiorna(), content_type="text/html"))
    pagina.route("http://ponte/tornato", lambda r: r.fulfill(body="<p>eccomi</p>", content_type="text/html"))
    pagina.route("http://ponte/__schermo/**", lambda r: r.fulfill(json=stati.pop(0)))
    pagina.goto("http://ponte/")
    pagina.wait_for_function("() => document.querySelectorAll('#passi li').length === 2")
    assert not pagina.is_visible("#avviso")
    pagina.wait_for_function("() => document.querySelectorAll('#passi li.fatto').length === 1")
    assert pagina.is_visible("#riprova")
    pagina.wait_for_url("http://ponte/tornato")
    assert errori == []
    pagina.close()


def test_dal_collegamento_chiuso_ci_si_ricollega(navigatore):
    pagina = navigatore.new_page(viewport={"width": 1320, "height": 860})
    errori: list[str] = []
    pagina.on("pageerror", lambda e: errori.append(str(e)))
    pagina.add_init_script("window.volte = 0; window.pywebview = {api: {ricollegati: () => { window.volte += 1; }}};")
    pagina.route("http://ponte/", lambda r: r.fulfill(body=pagine.collegamento_chiuso(), content_type="text/html"))
    pagina.goto("http://ponte/")
    pagina.click("text=Ricollegati")
    assert pagina.evaluate("window.volte") == 1
    assert errori == []
    pagina.close()


def test_senza_movimento_niente_si_rompe(navigatore):
    pagina, errori = _apri(navigatore, pagine.attesa("Prova", passi=["Uno"]), fermo=True)
    pagina.wait_for_timeout(300)
    fermo = _corpo(pagina)
    pagina.wait_for_timeout(1500)
    assert _umore(pagina) == ""
    visto = _corpo(pagina)
    pagina.wait_for_timeout(500)
    assert _corpo(pagina) == visto
    assert fermo and visto
    assert pagina.evaluate("window.finisci()") is True
    assert errori == []
    pagina.close()


def test_la_finestrina_esce_solo_quando_glielo_si_dice(navigatore):
    pagina = navigatore.new_page(viewport={"width": 560, "height": 640})
    errori: list[str] = []
    pagina.on("pageerror", lambda e: errori.append(str(e)))
    pagina.add_init_script(
        "window.pywebview = {api: {stato: () => Promise.resolve({passo: 'apertura', "
        "versione: '0', titolo: 'Apro', detto: ''}), come_va_l_apertura: () => "
        "Promise.resolve(3), dettaglio_dell_apertura: () => Promise.resolve("
        "{cosa: '', secondi: 0, fatti: []})}};")
    html = pagine.finestrina("0.0.0")
    pagina.route("http://finestrina/", lambda r: r.fulfill(body=html, content_type="text/html"))
    pagina.goto("http://finestrina/")
    sezione = "document.querySelector(\"[data-passo='apertura']\")"
    pagina.wait_for_function(f"() => !{sezione}.hidden")
    pagina.wait_for_timeout(1500)
    assert pagina.evaluate(f"!{sezione}.classList.contains('esce')")
    assert pagina.evaluate("window.finisci()") is True
    pagina.wait_for_timeout(finestre.DURATA_DELL_USCITA * 1000)
    _fino_a(pagina, f"parseFloat(getComputedStyle({sezione}).opacity) < 0.05")
    assert errori == []
    pagina.close()
