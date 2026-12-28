from __future__ import annotations

import json

import pytest

from officina.web.aspetto_nuovo import disegnate
from officina.web.strade import base
from prove.test_barra_alta_nel_browser import accendi
from prove.test_luoghi_nel_browser import apri
from prove.test_persone_nuove import gente  # noqa: F401

pytest.importorskip("playwright.sync_api")

REGISTRA = """() => {
    window.__voli = [];
    addEventListener("pagereveal", () => setTimeout(() => window.__voli.push(document.documentElement.dataset.vola || ""), 0));
}"""


class PortaFinta:
    aperta = True
    troppi_sbagli = False
    chi = {"nome": "Portatile"}

    def collegato(self):
        return self.chi

    def codice(self):
        return "000", 1

    def stacca(self):
        self.chi = None


@pytest.fixture
def nuova(archivio_pieno, monkeypatch):
    accese = accendi(monkeypatch, *disegnate())
    next(accese)
    giro, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    pagina.add_init_script(f"({REGISTRA})()")
    yield pagina
    browser.close()
    giro.stop()
    next(accese, None)
    assert not errori


def test_dal_fisso_la_fotina_vola_nel_logo(nuova, monkeypatch):
    porta = PortaFinta()
    monkeypatch.setattr(base, "la_porta", lambda: porta)
    giri = {"n": 0}

    def lavori(rotta):
        giri["n"] += 1
        elenco = [{"nome": "Miglioramento", "percento": 40 + giri["n"]}]
        if giri["n"] < 2:
            elenco.append({"nome": "Volti", "percento": 90})
        rotta.fulfill(status=200, content_type="application/json", body=json.dumps({"lavori": elenco}))

    nuova.route("**/api/in-corso", lavori)
    nuova.goto("http://prova/schermo/coperta")
    nuova.wait_for_selector(".fi-lavori .finito")
    assert nuova.locator(".fi-lavori .finito em").get_attribute("aria-label") == "100%"
    nuova.locator(".fi-lavori .finito").wait_for(state="detached")
    assert nuova.locator(".fi h1 span").count() == 8
    porta.chi = None
    nuova.wait_for_selector(".alta .al-nome")
    assert nuova.evaluate("window.__voli") == ["barra"]


def test_il_benvenuto_scorre_nel_verso_del_passo(nuova):
    def da_dove():
        return nuova.evaluate("""() => document.querySelector('.bv h1').getAnimations()
            .map((moto) => moto.effect.getKeyframes()[0].transform)""")

    nuova.goto("http://prova/benvenuto")
    nuova.wait_for_load_state("networkidle")
    nuova.locator(".bv-piede .tasto-comando").click()
    nuova.wait_for_url("**/benvenuto/chiave")
    assert da_dove() == ["translateX(60px)"]
    nuova.locator(".bv-piede .bv-linea").click()
    nuova.wait_for_url("**/benvenuto")
    assert da_dove() == ["translateX(-60px)"]


def test_le_foto_corrono_sul_filo_dei_dispositivi(nuova):
    nuova.goto("http://prova/fuori?dove=computer")
    filo = nuova.locator(".nd-filo")
    corrono = """(filo) => filo.getAnimations({ subtree: true })
        .filter((moto) => moto.animationName === "nd-va").length"""
    assert filo.evaluate(corrono) == 0
    nuova.evaluate("document.querySelector('.nd-filo').toggleAttribute('data-va', true)")
    assert filo.evaluate(corrono) >= 5
    nuova.evaluate("document.querySelector('.nd-filo').toggleAttribute('data-va', false)")
    nuova.evaluate("document.dispatchEvent(new CustomEvent('conto', { detail: { peso_byte: 5 } }))")
    assert nuova.locator(".nd-una").count() == 4
    nuova.locator(".nd-una").first.wait_for(state="detached", timeout=4000)


def test_la_persona_si_apre_con_la_faccia_che_vola(gente, nuova):  # noqa: F811
    nuova.goto("http://prova/persone")
    nuova.click(f'#pe-persone .pe-faccia[data-gruppo="{gente[0]}"]')
    nuova.wait_for_selector(".pn-persona")
    nuova.wait_for_function("() => window.__voli.length")
    assert nuova.evaluate("window.__voli") == ["volto"]
    nuova.click("#ps-indietro")
    nuova.wait_for_selector(".pn-pagina")
    nuova.wait_for_function("() => window.__voli.length")
    assert nuova.evaluate("window.__voli") == ["volto"]


def test_tenere_premuta_una_faccia_la_sceglie(gente, nuova):  # noqa: F811
    nuova.goto("http://prova/persone")
    faccia = nuova.locator(f'#pe-persone .pe-faccia[data-gruppo="{gente[2]}"]')
    faccia.locator(".pe-tondo").hover()
    nuova.mouse.down()
    nuova.wait_for_selector(".pe-sceglie .pe-faccia.scelto")
    nuova.mouse.up()
    assert nuova.url.endswith("/persone")
    assert faccia.evaluate("(x) => x.classList.contains('scelto')")
    faccia.click()
    assert not faccia.evaluate("(x) => x.classList.contains('scelto')")


def test_una_faccia_si_trascina_su_chi_ha_il_nome(gente, nuova):  # noqa: F811
    nuova.goto("http://prova/persone")
    nuova.wait_for_timeout(900)
    da = nuova.locator(f'#pe-persone .pe-faccia[data-gruppo="{gente[2]}"] .pe-tondo').bounding_box()
    meta = nuova.locator(f'#pe-persone .pe-faccia[data-gruppo="{gente[1]}"] .pe-tondo').bounding_box()
    nuova.mouse.move(da["x"] + 40, da["y"] + 40)
    nuova.mouse.down()
    nuova.mouse.move(da["x"] + 60, da["y"] + 30, steps=3)
    nuova.mouse.move(meta["x"] + 50, meta["y"] + 50, steps=6)
    assert nuova.locator(".pn-unisci-a").inner_text() == "Unisci a Seconda"
    nuova.mouse.up()
    assert "Seconda" in nuova.locator("dialog.finestrina[open]").inner_text()
    nuova.locator("dialog.finestrina[open] [data-no]").click()
    nuova.locator("dialog.finestrina").wait_for(state="detached")
    assert nuova.locator(".pn-ombra, .pn-qui, .pn-via, .pe-faccia.scelto").count() == 0


def test_lo_scatto_torna_nella_sua_cella(nuova):
    nuova.goto("http://prova/")
    nuova.wait_for_selector(".scheda img.arrivata")
    nuova.locator(".scheda a.apri").nth(1).click()
    nuova.wait_for_selector(".pagina-foto #lastra-principale")
    nuova.add_init_script("""window.__torna = 0;
        new MutationObserver((voci) => voci.forEach((voce) => voce.addedNodes.forEach((cosa) => {
            if (cosa.classList?.contains("ga-dallo-scatto")) window.__torna += 1;
        }))).observe(document, { childList: true, subtree: true });""")
    nuova.locator(".sc-riga [data-torna]").click()
    nuova.wait_for_function("() => window.__torna === 1")
    nuova.locator(".ga-dallo-scatto").wait_for(state="detached")
    assert nuova.locator('.immagine[style*="hidden"]').count() == 0


def test_i_menu_della_barra_si_chiudono_piano(nuova):
    nuova.goto("http://prova/")
    tipo = nuova.locator('[data-gruppo="tipo"]')
    tipo.locator("summary").click()
    tipo.locator(".tendina-dentro").wait_for(state="visible")
    nuova.keyboard.press("Escape")
    assert tipo.evaluate("(x) => x.open") is False
    tipo.locator(".tendina-dentro").wait_for(state="hidden")


def test_tenere_premuto_un_filtro_lo_apre(nuova):
    nuova.goto("http://prova/")
    tipo = nuova.locator('[data-gruppo="tipo"]')
    tipo.locator("summary").hover()
    nuova.mouse.down()
    nuova.wait_for_selector('[data-gruppo="tipo"][open]')
    nuova.mouse.up()
    nuova.wait_for_timeout(100)
    assert tipo.evaluate("(x) => x.open")


def test_il_giro_dei_lavori_finisce_con_la_spunta(nuova):
    nuova.route("**/api/in-corso", lambda rotta: rotta.fulfill(status=204))
    nuova.goto("http://prova/")
    manda = """(elenco) => document.dispatchEvent(new CustomEvent("lavori-in-corso", { detail: elenco }))"""
    nuova.evaluate(manda, [{"nome": "Volti", "percento": 95}])
    nuova.wait_for_function("() => document.querySelector('.al-giro span').textContent === '95%'")
    nuova.evaluate(manda, [])
    nuova.wait_for_selector(".al-giro span svg")
    nuova.locator("#al-lavori").wait_for(state="hidden")


MOSSE = """() => {
    window.__mosse = [];
    const vera = Element.prototype.animate;
    Element.prototype.animate = function (...cose) {
        window.__mosse.push(this.className?.baseVal ?? this.className ?? "");
        return vera.apply(this, cose);
    };
}"""


def _mosse(pagina, classe):
    return pagina.evaluate("(classe) => window.__mosse.filter((nome) => String(nome).includes(classe)).length", classe)


def test_il_ventaglio_si_apre_e_l_anello_manda_l_onda(nuova):
    nuova.add_init_script(f"({MOSSE})()")
    nuova.goto("http://prova/importazione")
    nuova.wait_for_function("() => window.__mosse.some((nome) => nome.includes('an-titolo'))")
    nuova.goto("http://prova/intelligenza")
    nuova.wait_for_function("() => window.__mosse.some((nome) => nome.includes('in-fatto'))")
    nuova.locator(".ia-carta h2").nth(2).click()
    nuova.wait_for_function("() => window.__mosse.some((nome) => nome.includes('in-onda'))")
    nuova.wait_for_function("() => !document.querySelector('.in-onda')")


def test_senza_movimento_non_si_muove_niente(nuova):
    nuova.emulate_media(reduced_motion="reduce")
    nuova.add_init_script(f"({MOSSE})()")
    for pagina in ("importazione", "intelligenza", "miglioramento"):
        nuova.goto(f"http://prova/{pagina}")
        nuova.wait_for_timeout(300)
        assert nuova.evaluate("window.__mosse") == []
