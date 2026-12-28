from __future__ import annotations

import pytest
from PIL import Image

from officina.importazione.motore import Motore
from officina.ritocco import luce
from prove.test_ritocca_nel_browser import (_apri, _apri_lo_strumento, _pennellata, cliente,  # noqa: F401
                                            sync_api, turno_pulito)
from prove.test_ritocco import _file_di
from prove.test_ritocco_strumento import _ritocchi, _scatto_di


@pytest.fixture
def importato(archivio, tmp_path):
    dove = tmp_path / "foto"
    dove.mkdir()
    x = Image.linear_gradient("L").rotate(90).resize((900, 600))
    y = Image.linear_gradient("L").resize((900, 600))
    Image.merge("RGB", (x, y, Image.new("L", (900, 600), 120))).save(
        dove / "larga.jpg", quality=95)
    motore = Motore(archivio)
    motore.prepara([dove])
    motore.esegui()
    return archivio


def _luce(archivio, file_id):
    with archivio.lettura() as connessione:
        return luce.di_file(connessione, file_id)


def _cursore(pagina, quale, valore):
    pagina.locator(quale).evaluate(
        "(c, v) => { c.value = v; c.dispatchEvent(new Event('input', { bubbles: true }));"
        " c.dispatchEvent(new Event('change', { bubbles: true })); }", valore)


def _trascina(pagina, quale, dx, dy):
    scatola = pagina.locator(quale).bounding_box()
    x, y = scatola["x"] + scatola["width"] / 2, scatola["y"] + scatola["height"] / 2
    pagina.mouse.move(x, y)
    pagina.mouse.down()
    pagina.mouse.move(x + dx / 2, y + dy / 2)
    pagina.mouse.move(x + dx, y + dy)
    pagina.mouse.up()


def _apri_la_foto(pagina, scatto_id):
    pagina.goto(f"http://prova/scatto/{scatto_id}")
    _apri_lo_strumento(pagina)


def test_la_luce_si_regola_si_annulla_si_salva_e_si_ritrova(cliente, importato):  # noqa: F811
    file_id = _file_di(importato, "larga.jpg")
    scatto_id = _scatto_di(importato, file_id)
    with sync_api.sync_playwright() as p:
        browser, pagina, errori = _apri(p, cliente)
        _apri_la_foto(pagina, scatto_id)
        salva = pagina.locator("[data-rt-salva]")
        assert salva.is_disabled()
        pagina.locator('[data-rt-modo="luci"]').click()
        assert pagina.locator("[data-rt-pixela]").is_hidden()
        _cursore(pagina, '[data-rt-luce="luce"]', 60)
        _cursore(pagina, '[data-rt-luce="colore"]', 3)
        assert "+60" in pagina.locator(".rt-luci label").first.inner_text()
        assert pagina.locator('[data-rt-luce="colore"]').input_value() == "0"
        assert "rt-luce" in pagina.locator("[data-rt-foto]").evaluate("(f) => f.style.filter")
        pagina.keyboard.press("Control+z")
        pagina.keyboard.press("Control+z")
        assert salva.is_disabled()
        _cursore(pagina, '[data-rt-luce="calore"]', -40)
        _cursore(pagina, '[data-rt-luce="luce"]', 35)
        assert pagina.locator("#ritocca .rt-aiuto").is_hidden()
        pagina.wait_for_timeout(700)
        pillola, acceso = (pagina.locator(q).bounding_box() for q in (
            ".rt-modi .st-pillola", '[data-rt-modo="luci"]'))
        assert abs(pillola["x"] - acceso["x"]) < 2 and abs(pillola["width"] - acceso["width"]) < 2
        with pagina.expect_navigation():
            salva.click()
        attesa = {"luce": 35, "ombre": 0, "contrasto": 0, "colore": 0, "calore": -40}
        assert _luce(importato, file_id) == attesa
        _apri_la_foto(pagina, scatto_id)
        pagina.locator('[data-rt-modo="luci"]').click()
        assert pagina.locator('[data-rt-luce="calore"]').input_value() == "-40"
        assert "senza-luce" in pagina.locator("[data-rt-foto]").get_attribute("src")
        assert salva.is_disabled()
        pagina.locator("[data-rt-spenta]").click()
        with pagina.expect_navigation():
            salva.click()
        assert _luce(importato, file_id) is None
        assert not errori, errori
        browser.close()


def test_si_ritaglia_si_raddrizza_e_nasce_una_foto_accanto(cliente, importato, tmp_path):  # noqa: F811
    file_id = _file_di(importato, "larga.jpg")
    scatto_id = _scatto_di(importato, file_id)
    fatta = tmp_path / "foto" / "larga (1).jpg"
    with sync_api.sync_playwright() as p:
        browser, pagina, errori = _apri(p, cliente)
        _apri_la_foto(pagina, scatto_id)
        _pennellata(pagina)
        pagina.locator('[data-rt-modo="rita"]').click()
        assert "foto nuova" in pagina.locator("[data-rt-stato]").inner_text()
        pagina.locator('[data-rt-rapporto="1"]').click()
        riquadro = pagina.locator("[data-rt-riquadro]")
        prima = riquadro.bounding_box()
        assert abs(prima["width"] - prima["height"]) < 2
        _trascina(pagina, '[data-rt-angolo="se"]', -120, -30)
        dopo = riquadro.bounding_box()
        assert dopo["width"] < prima["width"] - 80
        assert abs(dopo["width"] - dopo["height"]) < 2
        _trascina(pagina, "[data-rt-riquadro]", 5000, 0)
        foglio = pagina.locator("[data-rt-foglio]").bounding_box()
        mosso = riquadro.bounding_box()
        assert abs(mosso["x"] + mosso["width"] - foglio["x"] - foglio["width"]) < 2
        _cursore(pagina, "[data-rt-giro]", 6)
        assert "rotate(6deg)" in pagina.locator("[data-rt-foto]").evaluate("(f) => f.style.transform")
        with pagina.expect_navigation():
            pagina.locator("[data-rt-salva]").click()
        pagina.wait_for_selector("[data-annulla-ritaglio]")
        assert pagina.url != f"http://prova/scatto/{scatto_id}"
        with Image.open(fatta) as foto:
            assert abs(foto.width - foto.height) <= 1 and 300 < foto.width < 600
        assert _ritocchi(importato, file_id) == []
        pagina.locator("[data-annulla-ritaglio]").click()
        pagina.wait_for_url(f"http://prova/scatto/{scatto_id}")
        assert not errori, errori
        browser.close()


def test_uscire_dal_ritaglio_chiede_e_con_togli_si_ferma(cliente, importato, tmp_path):  # noqa: F811
    file_id = _file_di(importato, "larga.jpg")
    with sync_api.sync_playwright() as p:
        browser, pagina, errori = _apri(p, cliente)
        _apri_la_foto(pagina, _scatto_di(importato, file_id))
        pagina.locator("[data-rt-genere-togli]").click()
        _pennellata(pagina)
        pagina.locator('[data-rt-modo="rita"]').click()
        pagina.locator('[data-rt-rapporto="0.8"]').click()
        pagina.locator("[data-rt-salva]").click()
        assert "salvalo prima" in pagina.locator("[data-rt-stato]").inner_text()
        pagina.keyboard.press("Escape")
        pagina.locator("[data-rt-conferma]").wait_for(state="visible")
        assert len(list((tmp_path / "foto").iterdir())) == 1
        assert not errori, errori
        browser.close()
