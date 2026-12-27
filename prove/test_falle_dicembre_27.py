from __future__ import annotations

import base64
import json
import re
from pathlib import Path

import pytest

from officina.errori import ErroreOfficina
from officina.importazione import impronta
from officina.miglioria import coda, lavoro
from officina.programma import carta, sigillo, tracce_finestra
from officina.schermo import collega, patto
from officina.schermo import porta as porta_mod
from officina.sincronia import costruzione, formato
from prove import test_figli_col_forziere as col_forziere
from prove import test_schermo as di_schermo
from prove.ricevuti_finti import in_chiaro
from prove.test_miglioria import SCELTI, _riga
from prove.test_miglioria_coda_dall_archivio import _spia

PAGINE = Path(__file__).parents[1] / "officina" / "web" / "templates"
PAROLA = "questa-e-una-password"

casa = di_schermo.casa
porta = di_schermo.porta
in_chiaro_o_no = col_forziere.in_chiaro_o_no
chiuso = col_forziere.chiuso


def _domanda(porta, testo: bytes) -> bool:
    return porta._si_risponde_a(testo)


def test_senza_codice_il_fisso_risponde_solo_ai_suoi_portatili(porta):
    domanda = porta_mod.DOMANDA
    assert not _domanda(porta, domanda)
    assert not collega.cerca(secondi=0.6)
    di_schermo._abbina(porta)
    porta._togli_il_codice()
    assert not _domanda(porta, domanda)
    gettone, = [suo["gettone"] for suo in porta_mod.portatili().values()]
    buona = patto.domanda_firmata(domanda, gettone)
    assert _domanda(porta, buona)
    assert not _domanda(porta, patto.domanda_firmata(domanda, "0" * len(gettone)))
    for rotta in (buona + b" altro", buona[:-1], domanda + b" a b", b"altro" + buona,
                  domanda + b" \xff\xff \xff"):
        assert not _domanda(porta, rotta)
    trovati = collega.cerca(secondi=1.0)
    assert [voce["impronta"] for voce in trovati] == [porta.certificato.impronta]


def test_chi_sbaglia_la_password_dal_suo_portatile_non_ferma_gli_altri():
    from officina.web.strade.schermo import _PasswordDelForziere

    comune = _PasswordDelForziere()
    assert comune.di("uno")._chi == "portatile:uno"
    assert comune.di("due")._chi != comune.di("uno")._chi


class _WindowsFinto:
    rotto = False

    def c_e(self):
        return True

    def proteggi(self, dati: bytes) -> bytes:
        return b"chiuso" + bytes(b ^ 90 for b in dati)

    def sproteggi(self, dati: bytes) -> bytes:
        if self.rotto:
            raise ErroreOfficina("non si apre")
        return bytes(b ^ 90 for b in dati[6:])


@pytest.fixture
def windows(casa, monkeypatch):
    finto = _WindowsFinto()
    monkeypatch.setattr(sigillo, "PortaWindows", lambda: finto)
    monkeypatch.setattr(carta, "_aperti", ["", {}])
    return finto


def test_nella_carta_non_si_legge_dove_stanno_copia_e_computer(windows):
    segreti = {"copia_esterna": {"dove": "E:/SEGRETO"}, "fisso": {"nome": "PC-SEGRETO"},
               "portatili": {"uno": {"nome": "SEGRETO"}}}
    carta.scrivi({"modo": "fisso", **segreti})
    scritto = carta.file_carta().read_text(encoding="utf-8")
    assert "SEGRETO" not in scritto and "copia_esterna" not in scritto
    assert json.loads(scritto)["modo"] == "fisso"
    letta = carta.leggi()
    assert {chiave: letta[chiave] for chiave in segreti} == segreti
    letta["fisso"]["nome"] = "cambiato"
    assert carta.leggi()["fisso"]["nome"] == "PC-SEGRETO"
    carta.aggiorna(modo="schermo")
    assert carta.leggi()["copia_esterna"] == segreti["copia_esterna"]


def test_se_windows_non_apre_la_carta_il_programma_parte_e_non_perde_niente(windows, monkeypatch):
    carta.scrivi({"modo": "fisso", "copia_esterna": {"dove": "E:/x"}})
    monkeypatch.setattr(carta, "_aperti", ["", {}])
    windows.rotto = True
    assert carta.leggi()["modo"] == "fisso"
    carta.aggiorna(modo="schermo")
    windows.rotto = False
    assert carta.leggi()["copia_esterna"] == {"dove": "E:/x"}
    assert carta.leggi()["modo"] == "schermo"


def test_una_carta_vecchia_in_chiaro_si_legge_ancora(windows):
    dove = carta.file_carta()
    dove.parent.mkdir(parents=True, exist_ok=True)
    dove.write_text(json.dumps({"versione_carta": 1, "fisso": {"nome": "a"}}), encoding="utf-8")
    assert carta.leggi()["fisso"] == {"nome": "a"}
    carta.aggiorna(modo="schermo")
    scritta = json.loads(dove.read_text(encoding="utf-8"))
    assert "fisso" not in scritta and base64.b64decode(scritta[carta.CHIUSI])
    assert carta.leggi()["fisso"] == {"nome": "a"}


def test_fuori_dal_pacchetto_non_si_legge_il_nome_del_computer(archivio, tmp_path):
    from officina.modello import cambiamenti

    vero = "PC-SEGRETO-DI-CASA"
    cambiamenti.questa_macchina(archivio.connessione)
    archivio.connessione.execute("UPDATE macchine SET nome = ? WHERE codice = ?", (
        vero, cambiamenti.questa_macchina(archivio.connessione)["codice"]))
    archivio.connessione.commit()
    fatto = costruzione.costruisci(archivio, tmp_path / "scambio", PAROLA)
    fuori = b"".join(file.read_bytes() for file in Path(fatto.cartella).rglob("*")
                     if file.is_file())
    assert vero not in Path(fatto.cartella).name
    assert vero.encode() not in fuori
    assert formato.Carta.leggi(fatto.cartella).mittente_nome == formato.NOME_NEUTRO


def test_dopo_una_chiusura_di_colpo_i_resti_della_sincronia_se_ne_vanno(archivio):
    from officina.archivio import chiusura

    lavori = Path(archivio.dove.radice) / "lavoro"
    lavori.mkdir(exist_ok=True)
    for nome in ("sincronia-in-1.sqlite", "sincronia-in-1.sqlite-wal", "altro.sqlite"):
        (lavori / nome).write_bytes(b"x")
    assert chiusura._togli_le_sincronie(archivio.dove) == 2
    assert [file.name for file in lavori.glob("*.sqlite*")] == ["altro.sqlite"]


def test_la_finestra_dimentica_le_pagine_ma_tiene_le_preferenze(tmp_path):
    profilo = tmp_path / "EBWebView" / "Default"
    (profilo / "Sessions").mkdir(parents=True)
    (profilo / "Sessions" / "Tabs_1").write_bytes(b"x")
    (profilo / "Local Storage").mkdir()
    for nome in ("History", "History-journal", "Visited Links", "Preferences"):
        (profilo / nome).write_bytes(b"x")
    assert tracce_finestra.pulisci(tmp_path)
    assert sorted(file.name for file in profilo.iterdir()) == ["Local Storage", "Preferences"]
    assert tracce_finestra.pulisci(tmp_path / "non-c-e")


def test_se_la_finestra_tiene_un_file_si_riprova_e_non_si_rompe(tmp_path, monkeypatch):
    profilo = tmp_path / "EBWebView" / "Default"
    profilo.mkdir(parents=True)
    (profilo / "History").write_bytes(b"x")
    volte = []

    def occupato(pezzo):
        volte.append(pezzo)
        raise PermissionError

    monkeypatch.setattr(tracce_finestra, "_togli", occupato)
    assert tracce_finestra.pulisci(tmp_path, tentativi=3, pausa=0) is False
    assert len(volte) == 3


def test_i_titoli_delle_pagine_non_dicono_nomi():
    for nome in ("persona.html", "luogo.html", "oggetti-ripassa.html"):
        titolo = re.search(r"{% block titolo %}(.*?){% endblock %}",
                           (PAGINE / nome).read_text(encoding="utf-8")).group(1)
        assert "{{" not in titolo


def test_migliorando_un_ricevuto_l_originale_non_torna_mai_in_chiaro(chiuso):
    with chiuso.lettura() as connessione:
        scatto = connessione.execute("SELECT scatto_id FROM file_media").fetchone()[0]
        originale = Path(connessione.execute("SELECT percorso FROM percorsi").fetchone()[0])
    with chiuso.scrittura() as connessione:
        coda.metti(connessione, [scatto])
    durante = []

    def guarda(da_fare, al_passo, ricorda):
        esito = lavoro.lancia_la_stanza(da_fare, al_passo, ricorda)
        durante.append((originale.exists(), [f for f in in_chiaro(chiuso)
                                             if ".in-revisione" not in f]))
        return esito

    spia = _spia(guarda)
    miglioratore = lavoro.Miglioratore(chiuso, lancia=spia, motori_scelti=SCELTI)
    assert miglioratore.parti()
    assert miglioratore.lavoro.aspetta_che_finisca(120)
    assert not miglioratore.lavoro.guasto, miglioratore.lavoro.dettaglio
    assert durante and all(visto == (False, []) for visto in durante)
    assert all("ricevuto_chiuso" in visto for visto in spia.visti)
    [riga] = _riga(chiuso, coda.DA_RIVEDERE)
    assert riga["impronta_migliorata"] != impronta.del_file(
        lavoro.ricevuti.sul_disco(originale))
    assert not in_chiaro(chiuso)


def _versioni(testo: str) -> dict[str, str]:
    return dict(voce.split(";")[0].rstrip("\\ ").split("==") for voce in testo.splitlines()
                if "==" in voce and not voce.startswith((" ", "#")))


def test_ogni_libreria_che_si_scarica_ha_il_suo_numero_e_la_sua_impronta():
    from officina.programma import librerie

    del_programma = _versioni((PAGINE.parents[2] / "installatore" / "librerie-del-programma.txt")
                              .read_text(encoding="utf-8"))
    trovate: dict[str, dict] = {}
    for chiave, richieste in librerie.gruppi().items():
        voci = librerie.con_le_impronte(chiave)
        trovate[chiave] = _versioni("\n".join(voci))
        assert all(re.fullmatch(r"--hash=sha256:[0-9a-f]{64}", impronta)
                   for impronte in voci.values() for impronta in impronte)
        assert not {"torch", "torchvision"} & set(trovate[chiave])
        for richiesta in richieste:
            versione = richiesta.split(";")[0].split("==")[1].strip()
            assert trovate[chiave][librerie._nome(richiesta)] == versione, (
                "rilancia strumenti/impronte_librerie.py")
        for nome, versione in trovate[chiave].items():
            assert del_programma.get(nome, versione) == versione, nome
            if chiave == "miglioria":
                assert trovate["modelli"].get(nome, versione) == versione, nome


def test_un_elenco_senza_impronte_non_si_usa(tmp_path):
    from officina.programma import librerie

    rotto = tmp_path / "elenco.txt"
    for testo in ("", "[modelli]\n", "[modelli]\na==1\n"):
        rotto.write_text(testo, encoding="utf-8")
        with pytest.raises(ErroreOfficina):
            librerie.con_le_impronte("modelli", rotto)


__all__ = ["casa", "chiuso", "in_chiaro_o_no", "porta"]
