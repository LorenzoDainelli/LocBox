from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from officina.errori import OperazioneNonPermessa
from officina.modello import posti, viaggi


@pytest.fixture
def mondo(archivio_pieno):
    c = archivio_pieno.connessione
    scatti = [r[0] for r in c.execute("SELECT id FROM scatti WHERE fuori_archivio = 0 ORDER BY id")]
    c.execute("DELETE FROM posti_negli_scatti")
    c.execute("UPDATE scatti SET latitudine = NULL, longitudine = NULL, giorno = NULL, posto_non_so = 0")
    casa = posti.crea(c, "Casa finta", None)
    cucina = posti.crea(c, "Cucina finta", casa)
    mare = posti.crea(c, "Mare finto", None)
    posti.metti_coordinate(c, casa, 45.0, 7.6)
    giorni = [("2024-01-03", cucina), ("2024-01-05", casa), ("2024-02-01", casa),
              ("2024-02-10", mare), ("2024-06-01", casa)]
    for scatto, (giorno, dove) in zip(scatti, giorni, strict=False):
        c.execute("UPDATE scatti SET giorno = ? WHERE id = ?", (giorno, scatto))
        posti.metti(c, scatto, dove)
    lontano = scatti[len(giorni):len(giorni) + 3]
    for k, scatto in enumerate(lontano):
        c.execute("UPDATE scatti SET latitudine = ?, longitudine = 2.35, giorno = '2023-05-0' || ? "
                  "WHERE id = ?", (48.85 + (0.005 if k < 2 else 1.0) * k, k + 1, scatto))
    c.commit()
    return {"c": c, "casa": casa, "cucina": cucina, "mare": mare, "lontano": lontano,
            "archivio": archivio_pieno}


def _dati(mondo, *periodo):
    return json.loads(viaggi.in_json(mondo["c"], *periodo))


def test_le_tappe_seguono_i_giorni_e_le_stanze_stanno_nella_casa(mondo):
    dati = _dati(mondo)
    assert [(t["luogo"], t["dal"], t["al"], t["scatti"]) for t in dati["tappe"]] == [
        (mondo["casa"], "2024-01-03", "2024-02-01", 3), (mondo["casa"], "2024-06-01", "2024-06-01", 1)]
    assert dati["tappe"][0]["dentro"] == ["Cucina finta"]
    assert all(len(f) == 3 for t in dati["tappe"] for f in t["foto"])
    assert [voce["id"] for voce in dati["fermi"]] == [mondo["mare"]]
    assert {voce["id"]: voce["scatti"] for voce in dati["luoghi"]} == {mondo["casa"]: 4}


def test_il_periodo_taglia_i_viaggi(mondo):
    dati = _dati(mondo, "2024-06-01", "2024-12-31")
    assert [t["dal"] for t in dati["tappe"]] == ["2024-06-01"] and not dati["gruppi"]


def test_gli_scatti_vicini_senza_luogo_fanno_un_gruppo(mondo):
    gruppi = _dati(mondo)["gruppi"]
    assert [g["scatti"] for g in gruppi] == [2, 1]
    assert viaggi.scatti_del_gruppo(mondo["c"], gruppi[0]["primo"], 2) == mondo["lontano"][:2]
    with pytest.raises(OperazioneNonPermessa):
        viaggi.scatti_del_gruppo(mondo["c"], gruppi[0]["primo"], 5)


def test_un_gruppo_diventa_un_luogo_e_si_annulla(mondo):
    from officina.web.server import app

    cliente = TestClient(app, client=("127.0.0.1", 51000))
    gruppo = cliente.get("/api/luoghi/viaggi").json()["gruppi"][0]
    esito = cliente.post("/api/luoghi/gruppo", data={
        "primo": gruppo["primo"], "quanti": gruppo["scatti"], "nome": "Città finta",
        "lat": gruppo["lat"], "lon": gruppo["lon"]}).json()
    assert esito["messi"] == 2 and esito["nome"] == "Città finta"
    dopo = cliente.get("/api/luoghi/viaggi").json()
    assert [g["scatti"] for g in dopo["gruppi"]] == [1]
    assert dopo["tappe"][0]["luogo"] == esito["posto_id"]
    cliente.post("/api/luoghi/annulla", data={"mossa": esito["mossa"]})
    assert [g["scatti"] for g in cliente.get("/api/luoghi/viaggi").json()["gruppi"]] == [2, 1]


def test_scollegare_un_luogo_lo_rimette_fra_quelli_da_mettere(mondo):
    from officina.web.server import app

    cliente = TestClient(app, client=("127.0.0.1", 51000))
    assert cliente.post("/api/luoghi/scollega", data={"nodo_id": mondo["casa"]}).json()["fatto"]
    dati = cliente.get("/api/luoghi/viaggi").json()
    assert mondo["casa"] in [voce["id"] for voce in dati["fermi"]] and not dati["tappe"]
