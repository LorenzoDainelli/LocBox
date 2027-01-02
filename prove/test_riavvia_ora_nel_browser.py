from __future__ import annotations

import pytest

from prove.test_impostazioni_subito_nel_browser import cliente  # noqa: F401
from prove.test_sagome_nel_browser import _apri

sync_api = pytest.importorskip("playwright.sync_api")

FINTO = """(come) => {
    const a = { canale: "beta", fase: "pronto_alla_prossima",
                trovato: { versione: "2.0.0-beta.999" }, fatti: 0, totale: 0 };
    window.chiesti = 0;
    window.pywebview = { api: new Proxy({}, { get: (_, nome) => async () => {
        if (nome === "aggiornamento") return a;
        if (nome !== "aggiorna_adesso") return null;
        window.chiesti += 1;
        await new Promise((ok) => { window.rispondi = ok; });
        if (come === "errore") return { errore: "Non ci riesco." };
        a.fase = "installo";
        return a;
    } }) };
    window.dispatchEvent(new Event("pywebviewready"));
}"""


@pytest.mark.parametrize("come, dopo, tasti", [
    ("bene", "Scaricato. Il programma si chiude e si aggiorna.", 0),
    ("errore", "Non ci riesco.", 2)])
def test_il_clic_si_vede_subito_e_poi_dice_come_va(cliente, come, dopo, tasti):  # noqa: F811
    with sync_api.sync_playwright() as p:
        browser, pagina, errori = _apri(p, cliente, 1440, 900)
        mancati = []
        pagina.on("response", lambda r: r.status >= 400 and mancati.append(r.url))
        pagina.goto("http://prova/impostazioni#programma")
        pagina.wait_for_load_state("networkidle")
        pagina.evaluate(FINTO, come)
        striscia = pagina.locator("#striscia-aggiornamento")
        riavvia = striscia.get_by_text("Riavvia ora", exact=True)
        riavvia.wait_for()
        riavvia.evaluate("(b) => { b.click(); b.click(); }")
        testo = striscia.locator('[data-aggiornamento="testo"]')
        assert testo.inner_text() == "Preparo l'aggiornamento…"
        assert striscia.locator("button:visible").count() == 0
        assert pagina.locator('[data-programma="aggiornamento"]').inner_text() == testo.inner_text()
        pagina.evaluate("() => window.rispondi()")
        sync_api.expect(testo).to_have_text(dopo)
        assert striscia.locator("button:visible").count() == tasti
        assert pagina.evaluate("() => window.chiesti") == 1
        assert mancati == ["http://prova/api/programma/aggiornamento"]
        assert len(errori) == 1, errori
        browser.close()
