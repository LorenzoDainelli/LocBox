from __future__ import annotations

import json
import re

import pytest
from fastapi.testclient import TestClient

from officina.modello import mappa, posti, scatti
from officina.modello.scatti import Filtro
from officina.web import vista


@pytest.fixture
def cliente(archivio_pieno):
    from officina.web import server

    return TestClient(server.app, client=("127.0.0.1", 51000))


def _con_gps(connessione) -> list:
    return connessione.execute(
        "SELECT id, latitudine, longitudine, giorno FROM scatti "
        "WHERE fuori_archivio = 0 AND latitudine IS NOT NULL ORDER BY id").fetchall()


@pytest.mark.parametrize("testo", [
    None, "", "1,2,3", "1,2,3,4,5", "a,b,c,d", "nan,0,1,1", "inf,0,1,1",
    "10,0,5,1", "-91,0,0,1", "0,0,91,1", "0,-181,1,0", "0,0,1,181",
    "1" * 25 + ",0,1,1",
])
def test_una_zona_sbagliata_non_diventa_un_filtro(testo):
    assert mappa.zona_da_testo(testo) is None


def test_la_zona_va_e_torna_dal_testo():
    zona = mappa.zona_da_testo(" 43.1234567, 10.5 ,44,11.25")
    assert zona == (43.123457, 10.5, 44.0, 11.25)
    assert mappa.zona_da_testo(mappa.zona_a_testo(zona)) == zona


@pytest.mark.parametrize("testo, giusto", [
    ("2024-02-29", "2024-02-29"), (" 2024-07-03 ", "2024-07-03"),
    ("2023-02-29", None), ("2024-13-01", None), ("24-01-01", None),
    ("2024-01-01T10:00", None), ("", None), (None, None),
])
def test_solo_i_giorni_veri_passano(testo, giusto):
    assert mappa.giorno_valido(testo) == giusto


def test_il_filtro_della_zona_conta_solo_chi_ci_sta_dentro(archivio_pieno):
    connessione = archivio_pieno.connessione
    righe = _con_gps(connessione)
    assert righe, "le foto finte devono avere il GPS"
    uno = righe[0]
    zona = mappa.zona_attorno(uno["latitudine"], uno["longitudine"],
                              uno["latitudine"], uno["longitudine"])
    dentro = sum(1 for r in righe
                 if zona[0] <= r["latitudine"] <= zona[2]
                 and zona[1] <= r["longitudine"] <= zona[3])
    assert scatti.conta(connessione, Filtro(zona=zona)) == dentro
    assert scatti.conta(connessione, Filtro(zona=(-90.0, -180.0, 90.0, 180.0))) == len(righe)


def test_la_zona_a_cavallo_del_giorno_tiene_i_due_lati(archivio_pieno):
    connessione = archivio_pieno.connessione
    scatto_id = _con_gps(connessione)[0]["id"]
    connessione.execute("UPDATE scatti SET latitudine = 10, longitudine = 179.5 WHERE id = ?",
                        (scatto_id,))
    connessione.commit()
    assert scatti.conta(connessione, Filtro(zona=(9.0, 179.0, 11.0, -179.0))) >= 1
    assert scatto_id in [r["id"] for r in scatti.pagina(
        connessione, Filtro(zona=(9.0, 179.0, 11.0, -179.0)), 0, 100)]
    assert scatto_id not in [r["id"] for r in scatti.pagina(
        connessione, Filtro(zona=(9.0, -179.0, 11.0, 179.0)), 0, 1000)]


def test_la_zona_resta_nell_indirizzo_e_ha_la_sua_pillola(archivio_pieno):
    zona = (43.5, 10.25, 44.0, 11.0)
    filtro = Filtro(zona=zona, dal="2024-01-01", al="2024-12-31")
    parametri = vista.parametri_da_filtro(filtro)
    assert parametri["zona"] == "43.5,10.25,44,11"
    tornato = vista.filtro_da_parametri(parametri)
    assert tornato.zona == zona and tornato.dal == "2024-01-01"
    assert Filtro().e_vuoto()
    assert not Filtro(zona=zona).e_vuoto()
    pillole = vista.pillole_attive(archivio_pieno.connessione, filtro)
    della_zona = [p for p in pillole if p["testo"] == "in una zona della mappa"]
    assert len(della_zona) == 1
    assert "zona=" not in della_zona[0]["senza"]


def test_i_punti_si_raggruppano_e_contano_tutti(archivio_pieno):
    connessione = archivio_pieno.connessione
    risposta = mappa.punti(connessione)
    assert risposta["cifre"] == 3
    assert risposta["quanti"] == len(_con_gps(connessione))
    assert sum(p[2] for p in risposta["punti"]) == risposta["quanti"]


def test_con_troppi_punti_si_arrotonda_di_piu(archivio_pieno, monkeypatch):
    connessione = archivio_pieno.connessione
    tutti_i_punti = len(mappa.punti(connessione)["punti"])
    if tutti_i_punti < 2:
        pytest.skip("servono almeno due posizioni diverse")
    monkeypatch.setattr(mappa, "PUNTI_AL_MASSIMO", tutti_i_punti - 1)
    risposta = mappa.punti(connessione)
    assert risposta["cifre"] < 3
    assert len(risposta["punti"]) <= tutti_i_punti - 1 or risposta["cifre"] == 0
    assert risposta["quanti"] == len(_con_gps(connessione))


def test_il_periodo_restringe_i_punti(archivio_pieno):
    connessione = archivio_pieno.connessione
    datati = [r for r in _con_gps(connessione) if r["giorno"]]
    if not datati:
        pytest.skip("servono foto con data e GPS")
    giorno = datati[0]["giorno"]
    quanti = sum(1 for r in datati if r["giorno"] == giorno)
    assert mappa.punti(connessione, giorno, giorno)["quanti"] == quanti


def test_la_mappa_arriva_gia_pronta_e_la_seconda_volta_non_si_rifa(archivio_pieno, monkeypatch):
    from officina.web import server

    attesi = mappa.punti(archivio_pieno.connessione)
    rifatti = []
    vero = mappa._raggruppa
    with monkeypatch.context() as m, TestClient(server.app, client=("127.0.0.1", 51000)) as cliente:
        m.setattr(mappa, "_raggruppa", lambda *a: rifatti.append(1) or vero(*a))
        m.setattr("fastapi.routing.jsonable_encoder",
                  lambda *a, **k: pytest.fail("i punti non devono ripassare dal traduttore"))
        prima = cliente.get("/api/tempo/punti")
        dopo = cliente.get("/api/tempo/punti")
    assert prima.status_code == dopo.status_code == 200
    assert prima.headers["content-type"].startswith("application/json")
    assert prima.json() == dopo.json() == json.loads(json.dumps(attesi))
    assert len(rifatti) == 1


def test_una_posizione_impossibile_non_rompe_la_mappa(cliente, archivio_pieno):
    with archivio_pieno.scrittura() as connessione:
        quale = connessione.execute(
            "SELECT id FROM scatti WHERE fuori_archivio = 0 ORDER BY id LIMIT 1").fetchone()[0]
        connessione.execute("UPDATE scatti SET latitudine = 9e999, longitudine = 500 WHERE id = ?",
                            (quale,))
    risposta = cliente.get("/api/tempo/punti")
    assert risposta.status_code == 200
    assert all(-90 <= p[0] <= 90 and -180 <= p[1] <= 180 for p in risposta.json()["punti"])


def test_i_mesi_contano_gli_scatti_con_la_data(archivio_pieno):
    connessione = archivio_pieno.connessione
    mesi = mappa.mesi(connessione)
    con_data = connessione.execute(
        "SELECT count(*) FROM scatti WHERE fuori_archivio = 0 AND giorno IS NOT NULL"
    ).fetchone()[0]
    assert sum(m["quanti"] for m in mesi) == con_data
    assert all(re.fullmatch(r"\d{4}-\d{2}", m["mese"]) for m in mesi)
    assert all(m["col_luogo"] <= m["quanti"] for m in mesi)
    assert [m["mese"] for m in mesi] == sorted(m["mese"] for m in mesi)


def test_la_pagina_non_c_e_piu_e_porta_ai_luoghi(cliente):
    risposta = cliente.get("/tempo", follow_redirects=False)
    assert risposta.status_code == 303 and risposta.headers["location"] == "/luoghi"
    assert 'href="/tempo' not in cliente.get("/").text + cliente.get("/luoghi").text


def test_la_zona_da_le_miniature_e_la_strada_per_la_galleria(cliente, archivio_pieno):
    connessione = archivio_pieno.connessione
    uno = _con_gps(connessione)[0]
    zona = mappa.zona_attorno(uno["latitudine"], uno["longitudine"],
                              uno["latitudine"], uno["longitudine"])
    testo = mappa.zona_a_testo(zona)

    risposta = cliente.get("/api/tempo/zona", params={"zona": testo}).json()
    assert risposta["quanti"] == scatti.conta(connessione, Filtro(zona=zona))
    assert uno["id"] in [s["scatto_id"] for s in risposta["scatti"]]
    assert risposta["galleria"].startswith("/?")

    galleria = cliente.get(risposta["galleria"])
    assert galleria.status_code == 200
    assert "in una zona della mappa" in galleria.text


@pytest.mark.parametrize("parametri", [
    {}, {"zona": "x"}, {"zona": "1,2,3,4", "da": "-5"}, {"zona": "1,2,3,4", "da": "99999999999"},
    {"zona": "0,0,1,1", "dal": "2024-02-30"}, {"dal": "x", "al": "y"},
])
def test_le_strade_della_mappa_non_cadono(cliente, parametri):
    for strada in ("/api/tempo/punti", "/api/tempo/zona", "/tempo"):
        risposta = cliente.get(strada, params=parametri)
        assert risposta.status_code in (200, 422), (strada, parametri)


def test_la_mappa_del_mondo_e_dentro_il_programma():
    from pathlib import Path

    cartella = Path(vista.__file__).parent / "statici" / "mappa"
    for nome in ("mondo-largo.json", "mondo-vicino.json"):
        dati = json.loads((cartella / nome).read_text(encoding="utf-8"))
        assert dati["terra"] and dati["confini"]
    assert "Natural Earth" in (cartella / "FONTE.txt").read_text(encoding="utf-8")
