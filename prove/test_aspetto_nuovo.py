from __future__ import annotations

from datetime import date

import pytest

from officina.web import aspetto_nuovo


@pytest.fixture
def cartella(tmp_path, monkeypatch):
    (tmp_path / "nuovo").mkdir()
    for nome in ("luoghi.html", "persone.html"):
        (tmp_path / nome).write_text(f"vecchia {nome}", encoding="utf-8")
    for nome in ("luoghi.html", "_pezzo.html", "mai_vista.html"):
        (tmp_path / "nuovo" / nome).write_text(f"nuova {nome}", encoding="utf-8")
    monkeypatch.setattr(aspetto_nuovo, "CARTELLA", tmp_path)
    monkeypatch.delenv(aspetto_nuovo.VARIABILE, raising=False)
    return tmp_path


def _scritta(cartella, nome):
    return aspetto_nuovo.Pagine(directory=str(cartella)).get_template(nome).render()


def test_senza_accenderla_resta_la_pagina_di_prima(cartella, monkeypatch):
    monkeypatch.setattr(aspetto_nuovo, "PRONTE", frozenset())
    assert _scritta(cartella, "luoghi.html") == "vecchia luoghi.html"


def test_si_accende_solo_quella_chiesta(cartella, monkeypatch):
    monkeypatch.setenv(aspetto_nuovo.VARIABILE, "luoghi, persone")
    assert _scritta(cartella, "luoghi.html") == "nuova luoghi.html"
    assert _scritta(cartella, "persone.html") == "vecchia persone.html"


def test_una_pagina_pronta_si_puo_spegnere(cartella, monkeypatch):
    monkeypatch.setattr(aspetto_nuovo, "PRONTE", frozenset({"luoghi.html"}))
    assert _scritta(cartella, "luoghi.html") == "nuova luoghi.html"
    monkeypatch.setenv(aspetto_nuovo.VARIABILE, "")
    assert _scritta(cartella, "luoghi.html") == "vecchia luoghi.html"


def test_tutte_accende_solo_quelle_che_sostituiscono_una_pagina(cartella):
    assert aspetto_nuovo.accese("tutte") == {"luoghi.html"}


def test_ogni_pagina_pronta_esiste_davvero():
    assert aspetto_nuovo.PRONTE <= aspetto_nuovo.disegnate()


def test_si_accende_anche_un_pezzo_incluso_da_una_pagina_vecchia(cartella, monkeypatch):
    (cartella / "_pezzo.html").write_text("vecchio pezzo", encoding="utf-8")
    (cartella / "persone.html").write_text(
        "{% include '_pezzo.html' %}{{ ' acceso' if nuova('_pezzo.html') }}", encoding="utf-8")
    assert _scritta(cartella, "persone.html") == "vecchio pezzo"
    monkeypatch.setenv(aspetto_nuovo.VARIABILE, "_pezzo")
    assert _scritta(cartella, "persone.html") == "nuova _pezzo.html acceso"


@pytest.mark.parametrize("giorno, si", [
    (date(2026, 11, 30), False), (date(2026, 12, 1), True),
    (date(2027, 1, 6), True), (date(2027, 1, 7), False)])
def test_le_scene_di_natale_hanno_un_inizio_e_una_fine(giorno, si):
    assert aspetto_nuovo.e_natale(giorno) is si
