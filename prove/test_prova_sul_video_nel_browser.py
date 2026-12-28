from __future__ import annotations

import json
import os

from officina.web import prova_sul_video
from prove.test_pagine_nel_browser import _guarda, cliente, navigatore  # noqa: F401
from prove.test_prova_sul_video import _bravi, _prova, pronto, solo_facili  # noqa: F401

INDIRIZZO = "/api/prova-sul-video"


def test_la_pagina_mostra_i_confronti_e_quando_finisce_la_coda(
        pronto, cliente, navigatore, monkeypatch):  # noqa: F811
    prova, _ = _prova(pronto, _bravi(futuro=solo_facili, lontane_futuro=lambda f: True),
                      monkeypatch)
    prova._corri(pronto["file_id"], pronto["chiave"], pronto["video"])
    stato = prova.come_va()
    stato.update(sta_lavorando=True, tutto=12, manca=3600, in_pausa=False, prova_n=2, prova_di=5,
                 prova_cosa="modo", dove="modo 2 di 5")
    stato["coda"].update(numero=1, totale=3, attesa=["1:1", "1:2"], manca=7200)
    vero = cliente.request

    def finto(metodo, indirizzo, **altro):
        risposta = vero(metodo, indirizzo, **altro)
        if indirizzo == INDIRIZZO:
            import httpx

            return httpx.Response(200, json=stato)
        return risposta

    monkeypatch.setattr(cliente, "request", finto)
    letti = {}

    def leggi(pagina):
        pagina.locator("#bn-dettagli > summary").click()
        pagina.wait_for_function("document.querySelectorAll('#pv-tabelle table').length > 0")
        letti["tabelle"] = pagina.inner_text("#pv-tabelle")
        letti["dove"] = pagina.inner_text("#pv-dove")
        letti["largo"] = pagina.evaluate(
            "document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        if os.environ.get("FOTO_DELLA_PROVA"):
            pagina.screenshot(path=os.environ["FOTO_DELLA_PROVA"], full_page=True)

    assert _guarda(navigatore, cliente, "/prova-sul-video", leggi) == []
    assert "tutta la coda finisce" in letti["dove"] and "circa 2 h" in letti["dove"]
    for scritta in ("Memoria lunga e guida dal futuro insieme: fa meglio.",
                    "Insieme, contro la sola memoria lunga", "Solo in avanti",
                    "Correttore prudente, con memoria lunga e guida dal futuro",
                    "Correttore prudente, contro i due aiuti senza",
                    "Correttore che avvisa SAM, contro quello che non avvisa"):
        assert scritta in letti["tabelle"], scritta
    assert "undefined" not in letti["tabelle"] and letti["largo"]
    assert len(prova_sul_video.MISURE) == 13


def test_la_pagina_dice_da_dove_viene_l_errore(
        pronto, cliente, navigatore, monkeypatch):  # noqa: F811
    monkeypatch.setattr(prova_sul_video, "ogni_quanti", lambda: 20)
    prova, _ = _prova(pronto, _bravi(), monkeypatch, causa=True)
    prova._corri(pronto["file_id"], pronto["chiave"], pronto["video"])
    monkeypatch.setattr(prova_sul_video, "la_prova", lambda archivio: prova)
    letti = {}

    def leggi(pagina):
        pagina.locator("#bn-dettagli > summary").click()
        pagina.wait_for_function("document.querySelectorAll('#pv-tabelle table').length > 0")
        letti["tabelle"] = pagina.inner_text("#pv-tabelle")
        letti["largo"] = pagina.evaluate(
            "document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        if os.environ.get("FOTO_DELLA_CAUSA"):
            pagina.locator("#pv-tabelle h4").first.scroll_into_view_if_needed()
            pagina.screenshot(path=os.environ["FOTO_DELLA_CAUSA"])

    assert _guarda(navigatore, cliente, "/prova-sul-video", leggi) == []
    for scritta in ("Da dove viene l'errore", "Il doppio, dove SAM è incerto",
                    "Ancora di più", "I fotogrammi dove SAM sbaglia di più"):
        assert scritta in letti["tabelle"], scritta
    assert "undefined" not in letti["tabelle"] and "NaN" not in letti["tabelle"]
    assert letti["largo"]


def test_la_fila_salvata_si_riprende_e_si_svuota(
        pronto, cliente, navigatore, monkeypatch):  # noqa: F811
    prova, _ = _prova(pronto, _bravi(), monkeypatch)
    monkeypatch.setattr(prova_sul_video, "la_prova", lambda archivio: prova)
    voce = {"file_id": pronto["file_id"], "chiave": pronto["chiave"]}
    prova._ferme = [(voce["file_id"], voce["chiave"])]
    chieste = []
    vero = cliente.request

    def finto(metodo, indirizzo, **altro):
        if indirizzo == f"{INDIRIZZO}/avvia":
            import httpx

            chieste.append(altro["content"])
            return httpx.Response(200, json=prova.come_va())
        return vero(metodo, indirizzo, **altro)

    monkeypatch.setattr(cliente, "request", finto)

    def premi(pagina):
        pagina.wait_for_selector("#pv-riprendi:not([hidden])")
        assert pagina.inner_text("#pv-riprendi") == "Riprendi (1)"
        pagina.locator("#bn-dettagli > summary").click()
        assert "In fila, ferma." in pagina.inner_text("#pv-righe")
        if os.environ.get("FOTO_DELLA_FILA"):
            pagina.screenshot(path=os.environ["FOTO_DELLA_FILA"], full_page=True)
        pagina.click("#pv-riprendi")
        pagina.wait_for_function("() => !document.querySelector('#pv-riprendi').disabled")
        pagina.click("#pv-svuota")
        pagina.wait_for_selector("#pv-riprendi", state="hidden")

    assert _guarda(navigatore, cliente, "/prova-sul-video", premi) == []
    assert [json.loads(c) for c in chieste] == [{"voci": [voce]}]
    assert prova_sul_video.fila_salvata(pronto["archivio"]) == []


def test_i_dettagli_tecnici_si_copiano_dal_tasto_impostazioni(pronto, cliente, navigatore):  # noqa: F811
    letti = {}

    def leggi(pagina):
        pagina.evaluate("""() => Object.defineProperty(navigator, "clipboard", {
            value: { writeText: async (testo) => { window.copiato = testo; } },
        })""")
        pagina.locator('header.alta a[href="/impostazioni"]').click(button="right")
        pagina.wait_for_function("() => window.copiato")
        letti["copiato"] = pagina.evaluate("window.copiato")
        letti["tasti"] = pagina.get_by_text("Dettagli tecnici", exact=True).count()

    assert _guarda(navigatore, cliente, "/prova-sul-video", leggi) == []
    assert "prova sul video" in letti["copiato"] and letti["tasti"] == 0


def test_mentre_prova_la_percentuale_sta_in_alto_senza_scorrere(
        pronto, cliente, navigatore, monkeypatch):  # noqa: F811
    prova, _ = _prova(pronto, _bravi(futuro=solo_facili, lontane_futuro=lambda f: True), monkeypatch)
    prova._corri(pronto["file_id"], pronto["chiave"], pronto["video"])
    stato = prova.come_va()
    stato.update(sta_lavorando=True, tutto=34.8, manca=2400, in_pausa=False, dove="modo 2 di 5")
    stato["coda"].update(adesso=f"{pronto['file_id']}:{pronto['chiave']}", numero=1, totale=3, manca=7200)
    vero = cliente.request

    def finto(metodo, indirizzo, **altro):
        if indirizzo == INDIRIZZO:
            import httpx

            return httpx.Response(200, json=stato)
        return vero(metodo, indirizzo, **altro)

    monkeypatch.setattr(cliente, "request", finto)
    letti = {}

    def leggi(pagina):
        pagina.set_viewport_size({"width": 1440, "height": 760})
        letti["quanto"] = pagina.inner_text("#bn-quanto")
        letti["cosa"], letti["fine"] = pagina.inner_text("#bn-cosa"), pagina.inner_text("#bn-fine")
        letti["ferma"], letti["foto"] = pagina.locator("#pv-ferma").bounding_box(), pagina.locator("#bn-quadro").bounding_box()
        letti["numeri"] = pagina.locator("#bn-numeri").bounding_box()
        letti["velo"] = pagina.locator("#bn-quadro.lavora").count()
        if os.environ.get("FOTO_IN_PROVA"):
            pagina.screenshot(path=os.environ["FOTO_IN_PROVA"])

    assert _guarda(navigatore, cliente, "/prova-sul-video", leggi) == []
    assert letti["quanto"] == "34%" and "modo 2 di 5" in letti["cosa"] and letti["velo"] == 1
    assert "circa 40 min" in letti["fine"] and "prova 1 di 3" in letti["fine"]
    assert letti["ferma"]["y"] + letti["ferma"]["height"] < letti["foto"]["y"]
    assert letti["numeri"]["y"] + letti["numeri"]["height"] <= 760
