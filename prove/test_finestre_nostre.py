from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "officina" / "web"
PAGINE = [*sorted((WEB / "templates").rglob("*.html")), *sorted((WEB / "statici" / "js").glob("*.js"))]


def test_nessuna_finestra_del_browser():
    chiama = re.compile(r"(?<![\w.$])(?:window\.)?(?:alert|confirm|prompt)\(")
    trovate = [f"{f.name}: {riga.strip()[:90]}" for f in PAGINE
               for riga in f.read_text(encoding="utf-8").splitlines() if chiama.search(riga)]
    assert not trovate, trovate


def test_il_tasto_principale_ha_il_suo_colore():
    storti = [f.name for f in PAGINE
              if re.search(r"tasto-comando[^\"'`]*\bprimario\b", f.read_text(encoding="utf-8"))]
    assert not storti, storti


@pytest.fixture
def cliente(archivio):
    from fastapi.testclient import TestClient

    from officina.web.server import app

    return TestClient(app, client=("127.0.0.1", 51000))


def test_svuota_la_stampa_chiede_con_la_nostra_finestra(cliente, archivio, monkeypatch):
    import io

    from PIL import Image

    from officina.web.strade import stampa as strada
    sync_api = pytest.importorskip("playwright.sync_api")
    from prove.test_ritocca_nel_browser import _apri

    monkeypatch.setattr(strada, "_stampa", None)
    foto = io.BytesIO()
    Image.new("RGB", (300, 200), (90, 120, 60)).save(foto, "JPEG")
    cliente.post("/api/stampa/aggiungi", files=[("foto", ("a.jpg", foto.getvalue(), "image/jpeg"))])
    with sync_api.sync_playwright() as p:
        browser, pagina, errori = _apri(p, cliente)
        pagina.goto("http://prova/stampa")
        pagina.locator(".st-altro > summary").click()
        pagina.locator("#st-svuota").click()
        finestra = pagina.locator("dialog.finestrina[open]")
        finestra.wait_for()
        assert "stampa veloce" in finestra.inner_text()
        finestra.locator("[data-no]").click()
        finestra.wait_for(state="detached")
        assert len(strada.la_stampa(archivio).come_va()["foto"]) == 1
        assert not pagina.locator("#st-scarica").is_visible()
        assert not errori, errori
        browser.close()
