from __future__ import annotations

import pytest

from fastapi.testclient import TestClient

from officina.modello import nodi, persone, posti, storia

TAVOLE = ("scatti", "etichette", "persone", "persone_negli_scatti", "posti",
          "posti_negli_scatti", "volti", "volti_riferimento", "forse_stessa_persona",
          "corpi_delle_persone", "oggetti_trovati", "segnalazioni")


@pytest.fixture
def cliente(archivio_pieno):
    from officina.web.server import app

    return TestClient(app, client=("127.0.0.1", 51000))


def _com_e(archivio) -> dict:
    with archivio.lettura() as connessione:
        return {nome: sorted((tuple(riga) for riga in connessione.execute(
            f"SELECT * FROM {nome}")), key=repr) for nome in TAVOLE}


def _porta(cliente, come, zona):
    risposta = cliente.post(f"/api/{come}", data={"zona": zona})
    assert risposta.status_code == 200, risposta.text
    return risposta.json()


def _due_scatti(archivio) -> list[int]:
    with archivio.lettura() as connessione:
        return [riga[0] for riga in connessione.execute(
            "SELECT id FROM scatti WHERE fuori_archivio = 0 ORDER BY id LIMIT 2")]


def _avanti_e_indietro(cliente, archivio, zona, gesti):
    foto = [_com_e(archivio)]
    for dove, corpo, modo in gesti:
        risposta = cliente.post(dove, **{modo: corpo}, follow_redirects=False)
        assert risposta.status_code < 400, (dove, risposta.text)
        foto.append(_com_e(archivio))
        assert foto[-1] != foto[-2], dove
    for prima in reversed(foto[:-1]):
        assert _porta(cliente, "annulla", zona)["fatto"]
        assert _com_e(archivio) == prima
    assert not _porta(cliente, "annulla", zona)["fatto"]
    for dopo in foto[1:]:
        assert _porta(cliente, "rifai", zona)["fatto"]
        assert _com_e(archivio) == dopo
    assert not _porta(cliente, "rifai", zona)["fatto"]


@pytest.fixture
def cose(archivio_pieno):
    with archivio_pieno.scrittura() as connessione:
        chi = persone.crea(connessione)
        persone.chiama(connessione, chi, "Persona A")
        altra = persone.crea(connessione)
        return {"nodo": nodi.crea(connessione, "nodo_a", None), "chi": chi, "altra": altra,
                "posto": posti.crea(connessione, "luogo_a", None),
                "secondo": posti.crea(connessione, "luogo_b", None)}


def test_ogni_gesto_di_etichetta_va_avanti_e_indietro(cliente, archivio_pieno, cose):
    scatto = _due_scatti(archivio_pieno)[0]
    _avanti_e_indietro(cliente, archivio_pieno, "etichetta", [
        ("/api/etichetta", {"scatto_id": scatto, "nodo_id": cose["nodo"]}, "data"),
        ("/api/etichetta", {"scatto_id": scatto, "nodo_id": cose["nodo"], "stato": "no"}, "data"),
        ("/api/cuore", {"scatto_id": scatto, "acceso": 1}, "data"),
        ("/api/stella", {"scatto_id": scatto, "acceso": 1}, "data"),
        ("/api/persona-a-mano", {"scatto_id": scatto, "persona_id": cose["chi"]}, "data"),
        ("/api/nessuna-persona", {"scatto_id": scatto, "acceso": 1}, "data"),
        ("/api/luogo", {"scatto_id": scatto, "posto_id": cose["posto"]}, "data"),
        ("/api/luogo", {"scatto_id": scatto, "posto_id": cose["secondo"]}, "data"),
        ("/api/non-so-dove", {"scatto_id": scatto, "acceso": 1}, "data"),
        ("/api/etichetta", {"scatto_id": scatto, "nodo_id": cose["nodo"], "stato": "togli"},
         "data"),
    ])


def test_tanti_scatti_insieme_tornano_in_un_colpo(cliente, archivio_pieno, cose, monkeypatch):
    from officina.web.strade import galleria

    due = _due_scatti(archivio_pieno)
    monkeypatch.setattr(galleria, "BLOCCO", 1)
    prima = _com_e(archivio_pieno)
    esito = cliente.post("/scatti/in-blocco", json={
        "scatti": due, "azione": "nodo", "nodo_id": cose["nodo"]}).json()
    for _ in range(200):
        if cliente.get(f"/scatti/in-blocco/{esito['lavoro']}").json()["finito"]:
            break
    tornato = _porta(cliente, "annulla", "galleria")
    assert tornato["fatto"] and tornato["quanti"] == 2
    assert _com_e(archivio_pieno) == prima


def test_la_galleria_va_avanti_e_indietro(cliente, archivio_pieno, cose):
    due = _due_scatti(archivio_pieno)
    _avanti_e_indietro(cliente, archivio_pieno, "galleria", [
        ("/scatti/in-blocco", {"scatti": due, "azione": "cuore"}, "json"),
        ("/scatti/in-blocco", {"scatti": due, "azione": "data", "giorno": "2001-02-03"}, "json"),
        ("/api/luoghi/scatti", {"scatti": due, "posto_id": cose["posto"], "zona": "galleria"},
         "json"),
        ("/scatti/in-blocco", {"scatti": due, "azione": "fuori_archivio"}, "json"),
    ])


def test_i_luoghi_vanno_avanti_e_indietro(cliente, archivio_pieno, cose):
    due = _due_scatti(archivio_pieno)
    _avanti_e_indietro(cliente, archivio_pieno, "luoghi", [
        ("/api/luoghi/rinomina", {"nodo_id": cose["posto"], "nome": "luogo_c"}, "data"),
        ("/api/luoghi/coordinate", {"nodo_id": cose["posto"], "coordinate": "10.5, 20.5"}, "data"),
        ("/api/luoghi/scatti", {"scatti": due, "posto_id": cose["posto"]}, "json"),
        ("/api/luoghi/crea", {"nome": "luogo_d", "genitore_id": cose["posto"]}, "data"),
        ("/api/luoghi/unisci", {"da": cose["posto"], "verso": cose["secondo"]}, "data"),
        ("/api/luoghi/cestina", {"nodo_id": cose["secondo"]}, "data"),
    ])


def test_le_persone_vanno_avanti_e_indietro(cliente, archivio_pieno, cose):
    scatto = _due_scatti(archivio_pieno)[0]
    with archivio_pieno.scrittura() as connessione:
        persone.metti_a_mano(connessione, scatto, cose["chi"])
        persone.metti_a_mano(connessione, scatto, cose["altra"])
        persone.segna_forse(connessione, cose["chi"], cose["altra"], 0.5)
    _avanti_e_indietro(cliente, archivio_pieno, "persone", [
        (f"/api/persone/{cose['altra']}/rimanda", {}, "data"),
        (f"/api/persone/{cose['altra']}/ignora", {}, "data"),
        (f"/api/persone/{cose['altra']}/riprendi", {}, "data"),
        (f"/api/persone/{cose['chi']}/nome", {"nome": "Persona B"}, "data"),
        ("/persone/unisci", {"gruppi": [str(cose["altra"])], "verso": str(cose["chi"])}, "data"),
    ])


def test_quello_che_e_cambiato_dopo_non_si_tocca(cliente, archivio_pieno, cose):
    scatto = _due_scatti(archivio_pieno)[0]
    cliente.post("/api/etichetta", data={"scatto_id": scatto, "nodo_id": cose["nodo"]})
    with archivio_pieno.scrittura() as connessione:
        connessione.execute("UPDATE etichette SET stato = 'no' WHERE nodo_id = ?",
                            (cose["nodo"],))
    esito = _porta(cliente, "annulla", "etichetta")
    assert not esito["fatto"] and esito["rimasti"] == 1
    cliente.post("/api/luoghi/crea", data={"nome": "luogo_n"})
    with archivio_pieno.scrittura() as connessione:
        nuovo = connessione.execute("SELECT id FROM posti WHERE nome = 'luogo_n'").fetchone()[0]
        posti.crea(connessione, "dentro", nuovo)
    assert cliente.post("/api/annulla", data={"zona": "luoghi"}).status_code >= 400
    with archivio_pieno.lettura() as connessione:
        assert connessione.execute("SELECT count(*) FROM posti WHERE nome IN "
                                   "('luogo_n', 'dentro')").fetchone()[0] == 2


def test_un_gesto_nuovo_cancella_i_rifai(cliente, archivio_pieno, cose):
    scatto = _due_scatti(archivio_pieno)[0]
    cliente.post("/api/cuore", data={"scatto_id": scatto, "acceso": 1})
    _porta(cliente, "annulla", "etichetta")
    cliente.post("/api/stella", data={"scatto_id": scatto, "acceso": 1})
    assert not _porta(cliente, "rifai", "etichetta")["fatto"]


def test_le_pagine_hanno_storie_separate(cliente, archivio_pieno, cose):
    scatto = _due_scatti(archivio_pieno)[0]
    cliente.post("/api/cuore", data={"scatto_id": scatto, "acceso": 1})
    assert not _porta(cliente, "annulla", "galleria")["fatto"]
    assert cliente.post("/api/annulla", data={"zona": "altro"}).status_code >= 400


def test_l_annulla_dal_tasto_non_si_disfa_due_volte(cliente, archivio_pieno, cose):
    due = _due_scatti(archivio_pieno)
    mossa = cliente.post("/api/luoghi/scatti", json={
        "scatti": due, "posto_id": cose["posto"]}).json()["mossa"]
    cliente.post("/api/luoghi/annulla", data={"mossa": mossa})
    assert not _porta(cliente, "annulla", "luoghi")["fatto"]


def test_la_storia_non_cresce_senza_fine(archivio_pieno):
    mia = storia.Storia()
    riga = (storia.ETICHETTE, (1, 1), None, {"scatto_id": 1})
    for _ in range(storia.QUANTI_GESTI + 9):
        mia.segna(storia.ETICHETTA, storia.Gesto([riga]))
    assert len(mia.fatti[storia.ETICHETTA]) == storia.QUANTI_GESTI
    mia.segna(storia.ETICHETTA, storia.Gesto([riga] * (storia.QUANTE_RIGHE + 1)))
    assert not mia.fatti[storia.ETICHETTA]


def test_ogni_domanda_di_annulla_usa_un_indice(archivio_pieno):
    from officina.modello import storia

    c = archivio_pieno.connessione

    def come(domanda, quanti):
        return " ".join(r["detail"] for r in c.execute("EXPLAIN QUERY PLAN " + domanda, ("1",) * quanti))

    gruppi = [v for v in vars(storia).values() if isinstance(v, tuple)]
    tavole = {t for g in gruppi for t in g if isinstance(t, storia.Tavola)} | set(storia.tavole_delle_persone(c))
    assert len(tavole) > 12
    for t in tavole:
        dove = " AND ".join(f"{k} = ?" for k in t.chiave)
        assert come(f"SELECT * FROM {t.nome} WHERE {dove}", len(t.chiave)).startswith("SEARCH"), t.nome
    for (nome,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        for riga in c.execute(f'PRAGMA foreign_key_list("{nome}")').fetchall():
            if riga[2] in ("posti", "persone") and nome != "forse_stessa_persona":
                assert come(f'SELECT 1 FROM "{nome}" WHERE "{riga[3]}" = ? LIMIT 1', 1).startswith("SEARCH"), nome
