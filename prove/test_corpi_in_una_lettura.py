from __future__ import annotations

import hashlib
import shutil

import numpy
import pytest

from officina.corpi import maschere
from officina.corpi import motore as corpi_motore
from officina.corpi import oggetti as lavoro_oggetti
from officina.corpi import parti as lavoro_parti
from officina.corpi.rilevatore import Corpo
from officina.modello import oggetti, parti


@pytest.fixture
def archivio_vivo(tmp_path, monkeypatch, archivio_con_impronte):
    from officina.archivio import accesso

    mio = tmp_path / "vivo"
    shutil.copytree(archivio_con_impronte, mio)
    monkeypatch.setenv("OFFICINA_ARCHIVIO", str(mio))
    accesso.chiudi(con_copia=False)
    yield accesso.apri("finto")
    accesso.chiudi(con_copia=False)


def _numeri(immagine, parola: str) -> bytes:
    return hashlib.sha256(immagine.tobytes() + parola.encode()).digest()


class Separatore:

    def __init__(self, guasto: Exception | None = None):
        self.guasto = guasto
        self.letture = 0
        self.tenuta = None

    def _legge(self, immagine) -> None:
        if self.tenuta is not None and self.tenuta[0] is immagine:
            if self.tenuta[1]:
                return
            self.tenuta = (immagine, True)
        self.letture += 1

    def persone(self, immagine):
        self._legge(immagine)
        numeri = _numeri(immagine, "person")
        return [Corpo((0.05 + n * 0.3, 0.1, 0.25, 0.8), 0.9,
                      maschere.comprimi(numpy.ones((20, 20), dtype=bool)))
                for n in range(numeri[0] % 3)]

    def _trovati(self, immagine, parola, soglia):
        numeri = _numeri(immagine, parola)
        return [((numeri[n] / 400, numeri[n + 1] / 400, 0.2, 0.2), numeri[n + 2] / 255)
                for n in range(0, 12, 3) if numeri[n + 2] / 255 >= soglia]

    def cerca(self, immagine, parole, sicurezza_minima=None):
        if self.guasto:
            raise self.guasto
        self._legge(immagine)
        soglia = lavoro_parti.SICUREZZA_MINIMA if sicurezza_minima is None else sicurezza_minima
        return {p: self._trovati(immagine, p, soglia) for p in parole}

    def cerca_con_sagome(self, immagine, parole, sicurezza_minima=None):
        self._legge(immagine)
        soglia = oggetti.SICUREZZA_SALVATA if sicurezza_minima is None else sicurezza_minima
        return {p: [(*t, b"sagoma") for t in self._trovati(immagine, p, soglia)]
                for p in parole}

    def spegni(self):
        pass


class SeparatoreCheTiene(Separatore):

    def tieni(self, immagine):
        self.tenuta = (immagine, False)

    def lascia(self):
        self.tenuta = None


class Rilevatore:

    versione = "1-finto"

    def __init__(self, separatore):
        self.separatore = separatore

    def trova_e_prepara(self, immagine, intera=None, insieme=None):
        if insieme is not None:
            self.separatore.tieni(immagine)
        corpi = self.separatore.persone(immagine)
        if insieme is not None:
            insieme(immagine, bool(corpi))
            self.separatore.lascia()
        return corpi, None

    def spegni(self):
        pass


def _righe(archivio) -> dict:
    domande = {
        "corpi": "SELECT scatto_id, fotogramma, riquadro, sicurezza, maschera FROM corpi",
        "guardate": "SELECT scatto_id, parte_id, modello, versione, quante FROM parti_guardate",
        "parti": "SELECT t.scatto_id, t.file_id, t.parte_id, t.fotogramma, t.riquadro, "
                 "t.sicurezza, t.copertura, c.riquadro FROM parti_trovate t "
                 "LEFT JOIN corpi c ON c.id = t.corpo_id",
        "guardati": "SELECT scatto_id, oggetto_id, modello, versione, quanti "
                    "FROM oggetti_guardati",
        "oggetti": "SELECT scatto_id, file_id, oggetto_id, fotogramma, riquadro, sicurezza, "
                   "maschera, come, stato FROM oggetti_trovati"}
    with archivio.lettura() as connessione:
        return {nome: sorted(map(repr, map(tuple, connessione.execute(domanda))))
                for nome, domanda in domande.items()}


def _svuota(archivio) -> None:
    with archivio.scrittura() as connessione:
        for tabella in ("parti_trovate", "parti_guardate", "oggetti_trovati",
                        "oggetti_guardati", "aspetti", "corpi", "corpi_guardati"):
            connessione.execute(f"DELETE FROM {tabella}")


def _tutto(archivio, separatore) -> dict:
    corpi_motore.Passata(archivio, rilevatore=Rilevatore(separatore), intensita=100).esegui()
    lavoro_parti.Passata(archivio, cercatore=separatore).esegui()
    lavoro_oggetti.Passata(archivio, cercatore=separatore).esegui()
    return _righe(archivio)


def _parole(archivio) -> None:
    with archivio.scrittura() as connessione:
        parti.aggiungi(connessione, "Mano", "hand")
        parti.aggiungi(connessione, "Piede", "foot")
        oggetti.aggiungi(connessione, "Telefono", "phone")
        oggetti.aggiungi(connessione, "Bici", "bicycle")


@pytest.mark.parametrize("insieme", [1, 3])
def test_in_una_lettura_si_salvano_le_stesse_righe_di_tre_passate(
        archivio_vivo, monkeypatch, insieme):
    monkeypatch.setattr(corpi_motore.lettura, "quante_aperte_insieme", lambda: insieme)
    _parole(archivio_vivo)
    vecchio = Separatore()
    prima = _tutto(archivio_vivo, vecchio)
    with archivio_vivo.lettura() as connessione:
        assert connessione.execute(
            "SELECT count(*) FROM corpi c JOIN scatti s ON s.id = c.scatto_id "
            "WHERE s.genere = 'video'").fetchone()[0] > 0
    assert all(prima.values())
    _svuota(archivio_vivo)

    nuovo = SeparatoreCheTiene()
    passata = corpi_motore.Passata(archivio_vivo, rilevatore=Rilevatore(nuovo), intensita=100)
    passata.esegui()
    assert lavoro_parti.Passata(archivio_vivo, cercatore=nuovo).quanti_mancano() == 0
    assert _righe(archivio_vivo)["parti"] == prima["parti"]
    dopo = _tutto(archivio_vivo, nuovo)
    assert dopo == prima
    assert nuovo.letture < vecchio.letture * 0.6
    from officina.web import tecnici

    testo = tecnici._intelligenza()
    assert "tempi · corpi" in testo and "ultima passata" in testo
    risparmiate = int(testo.split("letture di SAM risparmiate: ")[1].split()[0])
    assert risparmiate == vecchio.letture - nuovo.letture
    assert "già pronti" in testo and "deposito al massimo in MB" in testo


def test_se_le_parole_si_rompono_i_corpi_restano_e_ci_pensa_il_passo_dopo(archivio_vivo):
    _parole(archivio_vivo)
    prima = _tutto(archivio_vivo, Separatore())
    _svuota(archivio_vivo)
    rotto = SeparatoreCheTiene(RuntimeError("rotto"))
    passata = corpi_motore.Passata(archivio_vivo, rilevatore=Rilevatore(rotto), intensita=100)
    fatto = passata.esegui()
    assert fatto.fatti and _righe(archivio_vivo)["corpi"] == prima["corpi"]
    assert not _righe(archivio_vivo)["guardate"]
    assert _tutto(archivio_vivo, Separatore()) == prima


def test_gli_oggetti_imparati_restano_al_loro_passo(archivio_vivo, monkeypatch):
    from officina.corpi import oggetti_imparati

    _parole(archivio_vivo)
    monkeypatch.setattr(oggetti_imparati, "esistono", lambda connessione: True)
    corpi_motore.Passata(archivio_vivo, rilevatore=Rilevatore(SeparatoreCheTiene()),
                         intensita=100).esegui()
    righe = _righe(archivio_vivo)
    assert righe["parti"] and not righe["guardati"]


def test_sam3_tiene_la_vista_solo_per_la_foto_detta(tmp_path):
    from PIL import Image

    from prove.test_parti_del_corpo import _Modello, _separatore

    modello = _Modello(True)
    separatore = _separatore(tmp_path, modello)
    separatore._testo = separatore._la_parola("person")
    foto, altra = Image.new("RGB", (200, 100)), Image.new("RGB", (200, 100))
    separatore.tieni(foto)
    separatore.guarda(foto)
    separatore.cerca(foto, ["hand", "foot"])
    separatore.cerca_con_sagome(foto, ["phone"])
    assert (modello.viste, modello.intere) == (1, 0)
    separatore.cerca(altra, ["hand"])
    assert modello.viste == 2
    separatore.lascia()
    separatore.guarda(foto)
    assert (modello.viste, modello.intere) == (2, 1)


def test_dentro_un_video_si_vede_a_che_fotogramma_si_e(archivio_vivo, monkeypatch):
    from officina import cronometro
    from officina.web import tecnici
    from officina.web.strade import comune, intelligenza

    monkeypatch.setattr(cronometro.OgniTanto.__init__, "__defaults__", (0.0,))
    _parole(archivio_vivo)
    separatore = Separatore()
    for passata in (corpi_motore.Passata(archivio_vivo, rilevatore=Rilevatore(separatore),
                                         intensita=100),
                    lavoro_parti.Passata(archivio_vivo, cercatore=separatore),
                    lavoro_oggetti.Passata(archivio_vivo, cercatore=separatore)):
        visti = []

        def al_passo(avanzamento, visti=visti):
            dove = intelligenza._dove_nello_scatto(avanzamento)
            if dove:
                visti.append((dove["quadro"], dove["quadri"]))

        passata.esegui(al_passo=al_passo)
        assert visti and all(1 <= quadro <= quadri for quadro, quadri in visti)
        assert max(quadro for quadro, _ in visti) > 1
    testo = tecnici._intelligenza()
    assert "tempi · oggetti" in testo and "tempi · parti del corpo" in testo
    assert "parole cercate in ogni foto: 2" in testo

    monkeypatch.setattr(comune, "passi_corpi", None)
    monkeypatch.setattr(comune.lavoro_corpi, "numeri", {})
    passata = lavoro_oggetti.Passata(archivio_vivo)
    passata.avanzamento.quadro, passata.avanzamento.quadri = 39, 212
    monkeypatch.setattr(passata, "esegui", lambda al_passo: al_passo(passata.avanzamento))
    intelligenza._passa_gli_oggetti(passata)
    assert comune.lavoro_corpi.numeri["fotogramma"] == "fotogramma 40 di 212"


def test_una_passata_ferma_a_meta_del_primo_video_dice_gia_i_tempi(tmp_path):
    import json

    from officina import cronometro

    posto = tmp_path / "tempi.json"
    posto.write_text(json.dumps({"scatti": 0, "totale": 300.0, "secondi": {"cercare": 290.0},
                                 "conti": {"fotogrammi": 100}, "versione": "x"}))
    assert cronometro.dettagli(posto, {})[0] == (
        "ultima passata · x · scatti 0 · foto e fotogrammi 100 · secondi l'uno 3.000"
        " · secondi 300")


def test_sam3_legge_ogni_parola_una_volta_sola_e_la_passa_gia_letta(tmp_path, monkeypatch):
    import contextlib
    import sys
    from types import SimpleNamespace

    from officina.corpi.sam3 import Separatore as Vero

    monkeypatch.setitem(sys.modules, "torch",
                        SimpleNamespace(inference_mode=contextlib.nullcontext))
    letture = []

    class Modello:
        def get_text_features(self, input_ids, attention_mask, return_dict):
            letture.append(input_ids)
            return ("letto", input_ids)

    class Testo:
        def __init__(self, valore):
            self.valore = valore

        def to(self, _dispositivo):
            return self.valore

    separatore = Vero(tmp_path)
    separatore._modello = Modello()
    separatore._preparatore = lambda text, return_tensors: {
        "input_ids": Testo(f"numeri di {text}"), "attention_mask": Testo(f"maschera di {text}")}
    for _ in range(3):
        for parola in ("mano", "sedia"):
            assert separatore._la_parola(parola) == {
                "text_embeds": ("letto", f"numeri di {parola}"),
                "attention_mask": f"maschera di {parola}"}
    assert letture == ["numeri di mano", "numeri di sedia"]
