from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from officina.archivio.database import tutti, uno
from officina.errori import OperazioneNonPermessa
from officina.modello import etichette, nodi


def _scatto(c) -> int:
    return c.execute("INSERT INTO scatti (genere, origine_data, creato_il) "
                     "VALUES ('foto','assente','2026-01-01T00:00:00')").lastrowid


def _attivi(c, genitore_id: int) -> list[str]:
    return [r["nome"] for r in tutti(
        c, "SELECT nome FROM nodi WHERE genitore_id = ? AND stato = 'attivo' ORDER BY nome",
        genitore_id)]


def _etichetta(c, scatto_id: int, nodo_id: int):
    riga = uno(c, "SELECT stato, origine FROM etichette WHERE scatto_id = ? AND nodo_id = ?",
               scatto_id, nodo_id)
    return None if riga is None else (riga["stato"], riga["origine"])


@pytest.fixture
def cliente(archivio):
    from officina.web.server import app

    return TestClient(app, client=("127.0.0.1", 51000), raise_server_exceptions=False)


def test_unire_due_nodi_con_un_figlio_dallo_stesso_nome_unisce_anche_i_figli(archivio, cliente):
    with archivio.scrittura() as c:
        via, resta = nodi.crea(c, "nodo_a", None), nodi.crea(c, "nodo_b", None)
        mare_via, mare_resta = nodi.crea(c, "Mare", via), nodi.crea(c, "Mare", resta)
        sotto_via, sotto_resta = nodi.crea(c, "Spiaggia", mare_via), nodi.crea(c, "Spiaggia", mare_resta)
        solo_via = nodi.crea(c, "Monti", via)
        uno_scatto, altro = _scatto(c), _scatto(c)
        etichette.metti(c, uno_scatto, mare_via, "si", "utente")
        etichette.metti(c, altro, sotto_via, "si", "utente")

    risposta = cliente.post("/api/albero/unisci", data={"nodo_id": via, "dentro": resta})

    assert risposta.status_code == 200
    with archivio.lettura() as c:
        assert _attivi(c, resta) == ["Mare", "Monti"]
        assert _attivi(c, mare_resta) == ["Spiaggia"]
        assert _etichetta(c, uno_scatto, mare_resta) == ("si", "utente")
        assert _etichetta(c, altro, sotto_resta) == ("si", "utente")
        for congelato in (via, mare_via, sotto_via):
            assert nodi.per_id(c, congelato)["stato"] == "congelato"
        assert nodi.per_id(c, solo_via)["genitore_id"] == resta


def test_unire_un_nodo_nel_padre_con_un_figlio_omonimo_non_si_rompe(archivio):
    with archivio.scrittura() as c:
        padre = nodi.crea(c, "nodo_p", None)
        fuori = nodi.crea(c, "nodo_x", padre)
        dentro = nodi.crea(c, "nodo_x", fuori)
        nodi.unisci(c, fuori, padre)
    with archivio.lettura() as c:
        assert nodi.per_id(c, dentro)["genitore_id"] == padre
        assert _attivi(c, padre) == ["nodo_x"]


def test_la_decisione_tua_vince_su_quella_del_programma(archivio):
    with archivio.scrittura() as c:
        via, resta = nodi.crea(c, "nodo_a", None), nodi.crea(c, "nodo_b", None)
        tuo, suo = _scatto(c), _scatto(c)
        etichette.metti(c, tuo, via, "si", "utente")
        etichette.metti(c, tuo, resta, "no", "sistema", 0.7)
        etichette.metti(c, suo, via, "no", "sistema", 0.7)
        etichette.metti(c, suo, resta, "si", "utente")
        nodi.unisci(c, via, resta)
    with archivio.lettura() as c:
        assert _etichetta(c, tuo, resta) == ("si", "utente")
        assert _etichetta(c, suo, resta) == ("si", "utente")


@pytest.mark.parametrize("stato", ["cestino", "congelato"])
def test_non_si_unisce_dentro_un_nodo_archiviato_o_nel_cestino(archivio, cliente, stato):
    with archivio.scrittura() as c:
        via, fermo = nodi.crea(c, "nodo_a", None), nodi.crea(c, "nodo_b", None)
        scatto = _scatto(c)
        etichette.metti(c, scatto, via, "si", "utente")
        nodi.cambia_stato(c, fermo, stato)
    with pytest.raises(OperazioneNonPermessa):
        with archivio.scrittura() as c:
            nodi.unisci(c, via, fermo)
    assert cliente.post("/api/albero/unisci", data={"nodo_id": via, "dentro": fermo}).status_code == 400
    with archivio.lettura() as c:
        assert nodi.per_id(c, via)["stato"] == "attivo"
        assert _etichetta(c, scatto, via) == ("si", "utente")


def _sagoma(c, scatto_id: int, file_id: int, nodo_id: int, fotogramma: int = -1) -> int:
    return c.execute(
        "INSERT INTO sagome (scatto_id, file_id, fotogramma, nodo_id, maschera, x, y, w, h, area, "
        "come, creata_il, cambiata_il) VALUES (?,?,?,?,x'00',0,0,1,1,1,'mano','2026-01-01','2026-01-01')",
        (scatto_id, file_id, fotogramma, nodo_id)).lastrowid


def test_unendo_due_nodi_passano_anche_le_sagome_e_nessuna_si_cancella(archivio_pieno):
    with archivio_pieno.scrittura() as c:
        via, resta = nodi.crea(c, "nodo_a", None), nodi.crea(c, "nodo_b", None)
        uno_, due = [(r["scatto_id"], r["id"]) for r in tutti(
            c, "SELECT id, scatto_id FROM file_media WHERE scatto_id IS NOT NULL ORDER BY id LIMIT 2")]
        sola = _sagoma(c, *uno_, via)
        doppia, gia = _sagoma(c, *due, via), _sagoma(c, *due, resta)
        parte = c.execute("INSERT INTO parti_del_corpo (nome, parola, creata_il, cambiata_il, nodo_id) "
                          "VALUES ('parte_a','hand','2026-01-01','2026-01-01',?)", (via,)).lastrowid

        fatto = nodi.unisci(c, via, resta)

        di_chi = {r["id"]: r["nodo_id"] for r in tutti(c, "SELECT id, nodo_id FROM sagome")}
        assert di_chi == {sola: resta, doppia: via, gia: resta}
        assert fatto["sagome"] == {"passate": 1, "rimaste": 1}
        assert uno(c, "SELECT nodo_id FROM parti_del_corpo WHERE id = ?", parte)["nodo_id"] == resta


def test_spostando_un_nodo_non_nascono_due_fratelli_con_lo_stesso_nome(archivio):
    with archivio.scrittura() as c:
        padre = nodi.crea(c, "nodo_p")
        nodi.crea(c, "nodo_x", padre)
        fuori = nodi.crea(c, "nodo_x")
        with pytest.raises(OperazioneNonPermessa, match="Unisci i due nodi"):
            nodi.sposta(c, fuori, padre)
        assert nodi.per_id(c, fuori)["genitore_id"] is None


def test_un_nodo_si_incastra_sopra_uno_con_lo_stesso_nome(archivio):
    with archivio.scrittura() as c:
        padre = nodi.crea(c, "nodo_p")
        sotto = nodi.crea(c, "nodo_x", padre)
        sopra = nodi.crea(c, "nodo_x")
        nodi.incastra(c, sopra, sotto)
        assert nodi.per_id(c, sopra)["genitore_id"] == padre
        assert nodi.per_id(c, sotto)["genitore_id"] == sopra
