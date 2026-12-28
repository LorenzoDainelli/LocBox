from __future__ import annotations

from officina.web.aspetto_nuovo import disegnate
from prove.test_barra_alta_nel_browser import accendi
from prove.test_etichetta_nuova import _aperta, pronto  # noqa: F401
from prove.test_luoghi_nel_browser import apri
from prove.test_movimenti_nuovi import MOSSE, _mosse, nuova  # noqa: F401
from prove.test_taglio_nel_browser import _con, _pronta


def test_l_etichetta_scelta_vola_sulla_foto(pronto, nuova):  # noqa: F811
    nuova.add_init_script(f"({MOSSE})()")
    _aperta(nuova)
    nuova.wait_for_function("() => window.__mosse.some((nome) => nome.includes('et-parte'))")
    nuova.wait_for_timeout(300)
    proposta = nuova.locator('#pillole .et-ia, #pillole-luogo .et-scappa:not(.et-mio)').first
    prima = _mosse(nuova, "copia-in-volo")
    proposta.click()
    nuova.wait_for_function("(prima) => window.__mosse.filter((nome) => nome.includes('copia-in-volo')).length > prima", arg=prima)
    nuova.wait_for_function("() => !document.querySelector('.copia-in-volo')")


def test_i_tasti_dell_editor_hanno_il_riquadro_che_segue(archivio, tmp_path, monkeypatch):
    accese = accendi(monkeypatch, *disegnate())
    next(accese)
    scatto = _con(archivio, tmp_path, monkeypatch)[1]
    giro, browser, pagina, errori = apri(archivio, 1440, 810)
    try:
        pagina.goto(f"http://prova/taglio/{scatto}")
        _pronta(pagina)
        dove = pagina.locator("#tg-inizio").bounding_box()
        testa = pagina.locator(".tg-linea-testa").bounding_box()
        assert abs(dove["y"] + dove["height"] / 2 - testa["y"] - testa["height"] / 2) < 3
        pagina.hover("#tg-inizio")
        pagina.wait_for_selector(".tg-trasporto > .st-pillola.c")
        largo = pagina.evaluate("() => document.querySelector('.tg-trasporto > .st-pillola').offsetWidth")
        assert abs(largo - pagina.evaluate("() => document.getElementById('tg-inizio').offsetWidth")) < 12
        pagina.mouse.move(700, 300)
        pagina.wait_for_function("() => !document.querySelector('.tg-trasporto > .st-pillola.c')")
    finally:
        browser.close()
        giro.stop()
        next(accese, None)
    assert not errori
