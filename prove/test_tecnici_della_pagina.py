from __future__ import annotations

import pytest

from officina.archivio.database import tutti, uno
from officina.web import tecnici
from prove.test_barra_alta_nel_browser import aperta, barra_nuova
from prove.test_tempi_delle_pagine import cliente

__all__ = ["aperta", "barra_nuova", "cliente"]

STRADA = "/api/dettagli-tecnici"


def _chiedi(cliente, pagina, **altro):
    risposta = cliente.post(STRADA, json={"pagina": pagina, **altro})
    assert risposta.status_code == 200, risposta.text
    return risposta.json()["testo"]


def _pagine():
    return sorted({"/", *tecnici.CONTI, *tecnici.FONTI, "/impostazioni", "/sistemare", "/doppioni"})


@pytest.mark.parametrize("pagina", _pagine())
def test_ogni_pagina_ha_i_suoi_dettagli_e_nessun_nome(cliente, archivio_pieno, pagina):
    connessione = archivio_pieno.connessione
    dove, _, parte = pagina.partition("#")
    dove = dove.replace("{scatto_id}", "1").replace("{persona_id}", "1")
    testo = _chiedi(cliente, dove, parte=parte)
    assert testo.startswith(f"dettagli tecnici · {pagina} · ")
    assert "non disponibile" not in testo
    nomi = [r["n"] for r in tutti(connessione, "SELECT nome AS n FROM nodi UNION "
                                  "SELECT nome FROM persone UNION SELECT nome FROM luoghi")]
    for nome in nomi:
        assert not nome or len(nome) < 4 or nome not in testo, nome


def test_le_fonti_sono_pagine_vere():
    from officina.web import server

    vere = {s.path for s in server.tutte_le_strade()}
    for pagina in (*tecnici.FONTI, *tecnici.CONTI):
        assert pagina.split("#")[0] in vere, pagina


def test_i_numeri_e_i_testi_della_pagina_non_escono(cliente, archivio_pieno):
    scatto = uno(archivio_pieno.connessione, "SELECT id FROM scatti ORDER BY id LIMIT 1")["id"]
    cliente.post("/api/tempi/azzera")
    cliente.get(f"/scatto/{scatto}", headers={"accept": "text/html"})
    testo = _chiedi(cliente, f"/scatto/{scatto}", richieste=["/cartella/segreta.jpg"],
                    errori=["TypeError · griglia.js · riga 12", "il nome di Mario"])
    assert "GET /scatto/{scatto_id} · 1 ·" in testo
    assert f"/scatto/{scatto}" not in testo
    assert "segreta" not in testo and "Mario" not in testo
    assert "errori nella pagina: 2" in testo
    assert "TypeError · griglia.js · riga 12" in testo


def test_solo_i_numeri_passano():
    righe = tecnici.solo_numeri({"fatti": 3, "nome": "Mario", "acceso": True, "Mario Rossi": 2,
                                 "guasti": ["Mario"], "guasto": "Mario", "dentro": {"quota": 0.5}})
    assert righe == ["fatti: 3", "acceso: sì", "guasti: 1 voci", "guasto: sì", "dentro.quota: 0.5"]


def test_i_dettagli_dicono_quale_passo_dei_corpi_gira_senza_altri_nomi():
    righe = tecnici.solo_numeri({"corpi": {"modelli": [
        {"nome": "parti", "titolo": "Mario", "fatti": 3, "totale": 1900, "adesso": True},
        {"nome": "Mario Rossi", "fatti": 1, "totale": 2}]}})
    assert righe == ["corpi.modelli: 2 voci", "corpi.passo.parti: 3 di 1900 · adesso"]


def test_le_risposte_sbagliate_si_contano():
    from officina.web import tempi

    tempi.azzera()
    tempi.segna("GET", "/persone", 0.01, 500)
    assert tempi.di_queste({"GET /persone"})[1].endswith(" · 500 per 1")
    tempi.azzera()
    assert len(tempi.di_queste({"GET /persone"})) == 1


FINTI = """() => {
    window.copiati = [];
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: {
        writeText: async (t) => { if (window.rotto) throw new Error('no'); window.copiati.push(t); } } });
}"""


def test_il_tasto_destro_copia_la_pagina_in_cui_sei(aperta):
    pagina, errori = aperta
    for dove, parte, attesa in (("/persone", "", "/persone"), ("/prova-sul-video", "", "/prova-sul-video"),
                                ("/banco-prove", "#gare", "/banco-prove#gare"),
                                ("/sistemare", "", "/sistemare")):
        pagina.goto("about:blank")
        pagina.goto(f"http://prova{dove}{parte}", wait_until="load")
        pagina.evaluate(FINTI)
        pagina.locator('header.alta a[href="/impostazioni"]').click(button="right")
        pagina.wait_for_function("() => window.copiati.length === 1")
        assert pagina.evaluate("() => window.copiati[0]").startswith(f"dettagli tecnici · {attesa} · ")
        pagina.locator("header.alta .al-ic.copiato .al-copiati").wait_for()
        assert pagina.locator(".mv-avviso").count() == 0
        assert pagina.evaluate("() => location.pathname") == dove
    assert not errori


def test_se_la_copia_non_riesce_il_testo_resta_selezionato(aperta):
    pagina, errori = aperta
    pagina.goto("http://prova/persone", wait_until="load")
    pagina.evaluate(FINTI)
    pagina.evaluate("() => { window.rotto = true; }")
    pagina.locator('header.alta a[href="/impostazioni"]').click(button="right")
    pagina.locator("#tecnici-a-mano").wait_for()
    assert pagina.evaluate("() => getSelection().toString()").startswith("dettagli tecnici · /persone")
    assert pagina.locator(".al-ic.copiato").count() == 0
    pagina.keyboard.press("Escape")
    assert pagina.locator("#tecnici-a-mano").count() == 0
    assert not errori


def test_con_l_albero_aperto_sopra_la_pagina_copia_l_albero(aperta):
    pagina, errori = aperta
    pagina.goto("http://prova/persone", wait_until="load")
    pagina.evaluate(FINTI)
    pagina.evaluate("""() => {
        let velo = document.getElementById('velo-albero');
        if (!velo) { velo = document.createElement('div'); velo.id = 'velo-albero'; document.body.append(velo); }
        velo.hidden = false; velo.style.pointerEvents = 'none';
        document.querySelector('header.alta a[href="/impostazioni"]')
            .dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true }));
    }""")
    pagina.wait_for_function("() => window.copiati.length === 1")
    assert pagina.evaluate("() => window.copiati[0]").startswith("dettagli tecnici · /albero · ")
    assert not errori
