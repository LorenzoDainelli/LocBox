from __future__ import annotations

from types import SimpleNamespace

import pytest

from officina.web.strade import base
from prove.test_luoghi_nel_browser import sync_api
from prove.test_barra_alta_nel_browser import accendi

LAVORI = [{"nome": "Volti", "percento": 63, "detto": ""},
          {"nome": "Miglioramento", "percento": None, "detto": "in attesa della scheda"}]

PASSA = "<style>@view-transition { navigation: auto; }</style>"


@pytest.fixture
def nuove(monkeypatch):
    yield from accendi(monkeypatch, "blocco.html", "schermo_coperta.html")


@pytest.fixture
def pagina():
    from pathlib import Path

    from officina.web.aspetto_nuovo import CARTELLA

    statici = CARTELLA.parent / "statici"
    gestore = sync_api.sync_playwright().start()
    pronto = Path("/opt/pw-browsers/chromium")
    try:
        browser = gestore.chromium.launch(executable_path=str(pronto) if pronto.exists() else None)
    except sync_api.Error as guasto:
        gestore.stop()
        pytest.skip(f"niente browser: {guasto}")
    foglio = browser.new_page(viewport={"width": 1440, "height": 810})
    foglio.guai = []
    foglio.on("pageerror", lambda errore: foglio.guai.append(str(errore)))
    foglio.route("**/statici/**", lambda rotta: rotta.fulfill(
        path=str(statici / rotta.request.url.split("/statici/")[1].split("?")[0])))
    yield foglio
    browser.close()
    gestore.stop()
    assert not foglio.guai


def _mostra(pagina, nome, **dati):
    impostazioni = {"movimento": True, "durata_gesto_ms": 180, "durata_scena_ms": 360}
    testo = base.pagine.get_template(nome).render(
        attributi_aspetto='data-tema="scuro"', impostazioni=impostazioni, **dati)
    pagina.route("http://prova/pagina", lambda rotta: rotta.fulfill(body=testo, content_type="text/html"))
    pagina.goto("http://prova/pagina")


def _ponte(pagina, giusta="tre parole insieme"):
    pagina.add_init_script("""window.pywebview = { api: {
        rientra: async (p) => p === %r ? { vai: "/dentro" } : { errore: "La password non è giusta." },
        rientra_con_windows: async () => ({ errore: "Windows non ha confermato." }) } };""" % giusta)
    pagina.route("http://prova/dentro", lambda rotta: rotta.fulfill(body=PASSA + "dentro", content_type="text/html"))


def test_il_blocco_dice_se_e_sbagliata_e_poi_apre(nuove, pagina):
    _ponte(pagina)
    _mostra(pagina, "blocco.html", con_windows=True, dorme=False)
    campo, detto = pagina.locator("#bl-modulo input"), pagina.locator("#bl-detto")
    assert pagina.evaluate("document.activeElement.name") == "password"
    pagina.keyboard.type("sbagliata")
    pagina.keyboard.press("Enter")
    pagina.wait_for_function("document.querySelector('#bl-detto').textContent.startsWith('Non è quella')")
    assert campo.input_value() == ""
    pagina.locator("#bl-windows").click()
    pagina.wait_for_function("document.querySelector('#bl-detto').textContent.startsWith('Windows')")
    pagina.wait_for_function("!document.querySelector('#bl-modulo').getAnimations().length")
    campo.fill("tre parole insieme")
    assert detto.inner_text() == ""
    pagina.locator("#bl-occhio").click()
    assert campo.get_attribute("type") == "text"
    pagina.locator(".bl-va").click()
    pagina.wait_for_url("http://prova/dentro")


def test_senza_il_programma_il_blocco_manda_la_password_come_prima(nuove, pagina):
    mandate = []
    pagina.route("http://prova/blocco/apri", lambda rotta: (
        mandate.append(rotta.request.post_data), rotta.fulfill(body=PASSA + "ok", content_type="text/html")))
    _mostra(pagina, "blocco.html", con_windows=False, dorme=True, testo_dorme="Ho cifrato di nuovo l'archivio.")
    assert pagina.locator(".fv.dorme").count() == 1
    pagina.keyboard.type("ciao")
    pagina.keyboard.press("Enter")
    pagina.wait_for_url("**/blocco/apri")
    assert mandate == ["password=ciao"]


def test_il_blocco_aspetta_dopo_troppi_tentativi(nuove, pagina):
    _ponte(pagina)
    _mostra(pagina, "blocco.html", con_windows=False, dorme=False, attesa_secondi=2, aspetta="Riprova fra 2 secondi.")
    assert "Riprova fra" in pagina.locator("#bl-detto").inner_text()
    assert pagina.locator("#bl.aspetta").count() == 1
    pagina.wait_for_function("!document.querySelector('#bl.aspetta')")
    assert pagina.locator("#bl-detto").inner_text() == ""


def test_il_fisso_racconta_i_lavori_e_torna_quando_si_scollega(nuove, pagina):
    stato = {"collegato": True}
    lavori = {"lavori": LAVORI}
    pagina.route("http://prova/api/schermo", lambda rotta: rotta.fulfill(json=stato))
    pagina.route("http://prova/api/in-corso", lambda rotta: rotta.fulfill(json=lavori))
    pagina.route("http://prova/", lambda rotta: rotta.fulfill(body=PASSA + "casa", content_type="text/html"))
    _mostra(pagina, "schermo_coperta.html", collegato=SimpleNamespace(nome="Portatile"))
    pagina.wait_for_function("document.querySelectorAll('#fi-lavori li:not([hidden])').length === 2")
    righe = pagina.locator("#fi-lavori")
    sync_api.expect(righe).to_contain_text("63", timeout=5000)
    assert "in attesa della scheda" in righe.inner_text()
    lavori["lavori"] = []
    pagina.locator(".fi-vuoto").wait_for(state="visible")
    assert pagina.locator(".fv.dorme").count() == 1
    stato["collegato"] = False
    pagina.wait_for_url("http://prova/")


def test_il_fisso_chiude_il_collegamento_con_la_stessa_strada(nuove, pagina):
    pagina.route("http://prova/api/**", lambda rotta: rotta.fulfill(json={"collegato": True, "lavori": []}))
    _mostra(pagina, "schermo_coperta.html", collegato=SimpleNamespace(nome="Portatile"))
    modulo = pagina.locator("#fi form")
    assert (modulo.get_attribute("method"), modulo.get_attribute("action")) == ("post", "/schermo/stacca")


PASSI = ("/benvenuto", "/benvenuto/chiave", "/benvenuto/modelli", "/benvenuto/cartella", "/benvenuto/lavoro")


@pytest.fixture
def dentro(archivio_pieno, monkeypatch):
    from prove.test_luoghi_nel_browser import apri

    accese = accendi(monkeypatch, "_novita.html", "benvenuto.html",
                     *(f"benvenuto-{nome}.html" for nome in ("chiave", "modelli", "cartella", "lavoro")))
    next(accese)
    gestore, browser, foglio, errori = apri(archivio_pieno, 1440, 810)
    yield foglio
    assert not errori
    browser.close()
    gestore.stop()
    next(accese, None)


def test_il_benvenuto_si_percorre_tutto_e_finisce_alle_foto(dentro):
    dentro.goto(f"http://prova{PASSI[0]}")
    for indirizzo, dopo in zip(PASSI, (*PASSI[1:], "/"), strict=True):
        assert dentro.url == f"http://prova{indirizzo}"
        assert dentro.locator(".bv-alto [aria-current]").count() == 1
        assert dentro.evaluate("document.documentElement.scrollWidth <= innerWidth")
        dentro.locator(".bv-piede .tasto-comando").click()
        dentro.wait_for_url(f"http://prova{dopo}")


@pytest.mark.parametrize("nome", ["benvenuto.html", "benvenuto-chiave.html", "benvenuto-modelli.html",
                                  "benvenuto-cartella.html", "benvenuto-lavoro.html"])
def test_il_benvenuto_nuovo_ha_gli_stessi_moduli(nome):
    import re

    from officina.web.aspetto_nuovo import CARTELLA

    def agganci(testo):
        return set(re.findall(r'(?:action|data-programma|data-programma-fai|id)="([^"{]+)"', testo))

    vecchia = agganci((CARTELLA / nome).read_text(encoding="utf-8"))
    if nome == "benvenuto.html":
        vecchia |= agganci((CARTELLA / "_forziere.html").read_text(encoding="utf-8"))
    assert vecchia <= agganci((CARTELLA / "nuovo" / nome).read_text(encoding="utf-8"))


@pytest.fixture
def con_novita(monkeypatch):
    from officina.programma import novita

    monkeypatch.setattr(novita, "da_leggere", lambda: novita.tutte()[:3])


def test_le_novita_si_leggono_si_girano_e_si_segnano(con_novita, dentro):
    segnate = []
    dentro.route("**/api/novita/lette", lambda rotta: (segnate.append(1), rotta.fulfill(json={"fatto": True})))
    dentro.goto("http://prova/persone")
    velo = dentro.locator("#velo-novita")
    assert velo.is_visible()
    dentro.wait_for_function("!document.querySelector('.nv-versione').classList.contains('attende')")
    assert "Da quando ci siamo visti" in dentro.locator("#novita-titolo").inner_text()
    dentro.locator("[data-vai=tecnico]").click()
    dentro.locator(".nv-tec").wait_for(state="visible")
    dentro.locator("[data-vai=semplice]").click()
    dentro.locator(".nv-elenco").wait_for(state="visible")
    dentro.locator("[data-parte=semplice] [data-ho-capito]").click()
    velo.wait_for(state="hidden")
    assert segnate == [1]
