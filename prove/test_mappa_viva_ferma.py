from __future__ import annotations

import json

import pytest

from .test_luoghi_nel_browser import apri
from .test_luoghi_nuovi import mondo, nuovi  # noqa: F401

CONTA = """(() => { const Vero = Worker; window.disegni = 0;
window.Worker = class extends Vero { postMessage(m, ...r) { if (m.numero) window.disegni++; super.postMessage(m, ...r); } }; })()"""


@pytest.mark.parametrize("arriva", (True, False))
def test_la_mappa_ferma_non_ridisegna(archivio_pieno, mondo, nuovi, arriva):  # noqa: F811
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        pagina.add_init_script(CONTA)
        if not arriva:
            pagina.route("**/mondo-vicino.json*", lambda r: r.fulfill(status=503, body=""))
        pagina.goto("http://prova/luoghi")
        pagina.wait_for_selector(".lv-tappa")
        pagina.wait_for_timeout(1500)
        for _ in range(4):
            pagina.keyboard.press("+")
            pagina.wait_for_timeout(450)
        pagina.wait_for_timeout(2500)
        prima = pagina.evaluate("window.disegni")
        pagina.wait_for_timeout(1500)
        assert 0 < prima < 60 and pagina.evaluate("window.disegni") == prima
        assert pagina.locator(".mv-strati canvas").count() <= 10
        assert not [e for e in errori if "503" not in str(e)], errori
    finally:
        browser.close()
        gestore.stop()


def _tanti():
    luoghi = [{"id": n, "nome": f"Luogo {n}", "genitore": None, "lat": 36 + n * 7 % 100 / 10,
               "lon": 7 + n * 13 % 110 / 10, "a_mano": True, "scatti": n + 1, "copertina": None}
              for n in range(1, 201)]
    tappe = [{"luogo": n * 17 % 200 + 1, "dal": f"{2010 + n // 40}-{n % 12 + 1:02d}-03",
              "al": f"{2010 + n // 40}-{n % 12 + 1:02d}-05", "foto": [[1, 1, 1.5]], "dentro": [],
              "scatti": 3} for n in range(600)]
    return {"mesi": [[f"{a}-{m:02d}", m] for a in range(2010, 2026) for m in range(1, 13)],
            "luoghi": luoghi, "tappe": tappe, "gruppi": [], "fermi": []}


def test_con_tanti_viaggi_la_pagina_resta_leggera(archivio_pieno, mondo, nuovi):  # noqa: F811
    gestore, browser, pagina, errori = apri(archivio_pieno, 1440, 810)
    try:
        pagina.route("**/api/luoghi/viaggi*", lambda r: r.fulfill(
            content_type="application/json", body=json.dumps(_tanti())))
        pagina.goto("http://prova/luoghi")
        pagina.wait_for_selector(".lv-tappa")
        pagina.wait_for_timeout(2500)
        misura = pagina.evaluate("""async () => {
            let lunghe = 0;
            new PerformanceObserver((l) => { for (const v of l.getEntries()) lunghe += v.duration; }).observe({ entryTypes: ["longtask"] });
            for (let k = 0; k < 4; k++) {
                document.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true, cancelable: true }));
                await new Promise((v) => setTimeout(v, 1200));
            }
            return lunghe;
        }""")
        print("LUNGHE", misura)
        assert pagina.locator("#lv-dove").inner_text() == "5 di 600"
        assert misura < 1500
        assert not errori, errori
    finally:
        browser.close()
        gestore.stop()
