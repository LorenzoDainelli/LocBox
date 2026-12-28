from __future__ import annotations

import pytest

from officina.archivio.database import tutti
from officina.modello import persone

from .test_barra_alta_nel_browser import accendi
from .test_luoghi_nel_browser import apri
from .test_scegli_il_volto import _volto

PAGINE = ("_navigazione.html", "persone.html", "persona.html", "mazzo.html", "cassetto.html")


@pytest.fixture
def nuove(monkeypatch):
    yield from accendi(monkeypatch, *PAGINE)


@pytest.fixture
def gente(archivio_pieno):
    c = archivio_pieno.connessione
    file = tutti(c, "SELECT id, scatto_id FROM file_media WHERE scatto_id IS NOT NULL "
                    "AND genere != 'video' ORDER BY id LIMIT 8")
    chi = []
    for quanti, nome in ((6, "Prima"), (4, "Seconda"), (3, None), (2, None), (1, None)):
        persona = persone.crea(c, nome)
        for riga in file[:quanti]:
            volto = _volto(c, riga["scatto_id"], persona)
            c.execute("UPDATE volti SET file_id = ?, riquadro = '[0.3,0.3,0.3,0.4]' WHERE id = ?",
                      (riga["id"], volto))
        chi.append(persona)
    c.execute("UPDATE persone SET stato = 'ignora' WHERE id = ?", (chi[4],))
    c.execute("INSERT INTO forse_stessa_persona (una_id, altra_id, somiglianza, nata_il) "
              "VALUES (?, ?, 0.5, '2026-01-01')", (chi[2], chi[0]))
    c.commit()
    return chi


def test_le_persone_nel_browser(archivio_pieno, gente, nuove):
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        for largo in (1100, 1440):
            pagina.set_viewport_size({"width": largo, "height": 810})
            for dove in ("/persone", "/persone/mazzo", "/persone/cassetto", f"/persone/{gente[0]}"):
                assert pagina.goto(f"http://prova{dove}").status == 200
                assert pagina.evaluate("document.documentElement.scrollWidth <= innerWidth"), dove
        pagina.goto("http://prova/persone")
        assert pagina.locator("#pe-persone .pe-faccia").count() == 4
        pagina.fill("#pe-cerca", "seco")
        assert pagina.locator("#pe-persone .pe-faccia:visible").count() == 1
        pagina.fill("#pe-cerca", "")
        pagina.locator("[data-unisci-via]").click()
        pagina.locator(f'.pe-faccia[data-gruppo="{gente[2]}"]').click()
        assert "1 gruppo" in pagina.locator("[data-unisci-testo]").inner_text()
        assert pagina.locator("[data-unisci-avanti]").is_enabled()
        pagina.locator("[data-unisci-annulla]").click()
        pagina.locator("#pe-linguetta-ignorati").click()
        assert pagina.locator("[data-riprendi]").is_visible()

        pagina.goto("http://prova/persone/mazzo")
        pagina.locator(".pn-coda a").nth(1).click()
        pagina.wait_for_url("**gruppo=*")
        pagina.locator(".pn-volti .mz-f").first.click()
        assert pagina.locator("#non-e-lui").is_enabled()
        pagina.fill("#nome", "Terza")
        with pagina.expect_navigation():
            pagina.locator("#dai-il-nome").click()

        pagina.goto(f"http://prova/persone/{gente[0]}")
        assert pagina.locator("#pn-scatti a").count() == 6
        pagina.locator('[aria-controls="pn-volti"]').click()
        assert pagina.locator("#pn-volti [data-volto]").count() == 6
        pagina.locator('[data-apri-finestra="insegna"]').click()
        assert pagina.locator("#insegna").is_visible()
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()
    assert "Terza" in [voce["nome"] for voce in persone.elenco(archivio_pieno.connessione)]
