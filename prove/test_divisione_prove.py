from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from prove import conftest, divisione
from strumenti import durate_prove

CASA = Path(__file__).resolve().parent.parent
QUANTI = range(1, 17)


def _finte() -> list[tuple[str, tuple]]:
    prove = [(f"prove/test_{f:02}.py::test_{n}", ("tmp_path",)) for f in range(40) for n in range(25)]
    prove += [(f"prove/test_pesanti.py::test_{n}", ("archivio_con_impronte", "navigatore"))
              for n in range(30)]
    note = divisione.leggi()
    if note:
        prove += [(f"prove/{nome}", ("archivio_pieno", "archivio_gia_importato"))
                  for nome in sorted(note["prove"])]
    return prove


def _durate() -> dict:
    return {"tipico": 0.2,
            "preparazioni": {"archivio_con_impronte": 40.0, "test_pesanti.py::navigatore": 3.0},
            "prove": {f"test_{f:02}.py::test_0": float(1 + f) for f in range(40)}}


def _con_il_gancio(monkeypatch, nomi: list, quanti: int) -> list[list]:
    pezzi = []
    for numero in range(1, quanti + 1):
        monkeypatch.setenv("OFFICINA_PEZZO", f"{numero}/{quanti}")
        prove = [SimpleNamespace(nodeid=nodeid, fixturenames=list(fixture))
                 for nodeid, fixture in nomi]
        lasciate = []
        config = SimpleNamespace(hook=SimpleNamespace(
            pytest_deselected=lambda items, dove=lasciate: dove.extend(items)))
        conftest.pytest_collection_modifyitems(config, prove)
        assert len(prove) + len(lasciate) == len(nomi)
        pezzi.append([p.nodeid for p in prove])
    return pezzi


def _una_volta_sola(pezzi: list[list], nomi: list) -> None:
    tutte = [nodeid for nodeid, _ in nomi]
    posto = {nodeid: indice for indice, nodeid in enumerate(tutte)}
    assert sorted(posto[n] for pezzo in pezzi for n in pezzo) == list(range(len(tutte)))
    for pezzo in pezzi:
        assert pezzo == sorted(pezzo, key=posto.__getitem__)


@pytest.mark.parametrize("quanti", QUANTI)
def test_ogni_prova_gira_una_volta_sola_col_file_vero(monkeypatch, quanti):
    nomi = _finte()
    _una_volta_sola(_con_il_gancio(monkeypatch, nomi, quanti), nomi)


@pytest.mark.parametrize("quanti", QUANTI)
def test_ogni_prova_gira_una_volta_sola_con_durate_molto_diverse(quanti):
    nomi = _finte()
    scelte = divisione.dividi(nomi, quanti, _durate())
    assert len(scelte) == len(nomi)
    assert set(scelte) == set(range(1, quanti + 1))


ROVINATI = [
    None, b"", b"{", b"\xff\xfe\x00", b"[]", b"3", b"null", b"[" * 100_000,
    b'{"tipico": 1}',
    b'{"tipico": 0, "preparazioni": {}, "prove": {}}',
    b'{"tipico": -1, "preparazioni": {}, "prove": {}}',
    b'{"tipico": NaN, "preparazioni": {}, "prove": {}}',
    b'{"tipico": true, "preparazioni": {}, "prove": {}}',
    b'{"tipico": "1", "preparazioni": {}, "prove": {}}',
    b'{"tipico": 1, "preparazioni": [], "prove": {}}',
    b'{"tipico": 1, "preparazioni": {}, "prove": []}',
    b'{"tipico": 1, "preparazioni": {}, "prove": {"a.py::b": Infinity}}',
    b'{"tipico": 1, "preparazioni": {"a": -3}, "prove": {}}',
    b'{"tipico": 1' + b"0" * 400 + b', "preparazioni": {}, "prove": {}}',
]


@pytest.mark.parametrize("contenuto", ROVINATI, ids=range(len(ROVINATI)))
def test_senza_un_file_buono_si_torna_a_una_a_testa(monkeypatch, tmp_path, contenuto):
    file = tmp_path / "durate.json"
    if contenuto is not None:
        file.write_bytes(contenuto)
    monkeypatch.setattr(divisione, "FILE_DELLE_DURATE", file)
    assert divisione.leggi() is None
    nomi = _finte()[:200]
    for quanti in QUANTI:
        pezzi = _con_il_gancio(monkeypatch, nomi, quanti)
        _una_volta_sola(pezzi, nomi)
        assert pezzi == [[n for n, _ in nomi[numero::quanti]] for numero in range(quanti)]


def test_il_file_del_progetto_si_legge():
    note = divisione.leggi()
    assert note and note["prove"] and note["preparazioni"]


def test_i_pezzi_durano_quasi_uguale():
    nomi, durate = _finte(), _durate()
    scelte = divisione.dividi(nomi, 16, durate)
    carichi = [0.0] * 16
    pronte = [set() for _ in range(16)]
    for (nodeid, fixture), scelta in zip(nomi, scelte):
        nome = divisione.chiave(nodeid)
        carichi[scelta - 1] += durate["prove"].get(nome, durate["tipico"])
        pronte[scelta - 1].update(fixture)
    for pezzo, fatte in enumerate(pronte):
        carichi[pezzo] += 40 * ("archivio_con_impronte" in fatte)
    assert max(carichi) - min(carichi) < 41


def test_una_preparazione_lunga_non_si_ripete_in_ogni_pezzo():
    nomi = _finte()
    scelte = divisione.dividi(nomi, 16, _durate())
    con_la_preparazione = {scelta for (_, fixture), scelta in zip(nomi, scelte)
                           if "archivio_con_impronte" in fixture}
    assert len(con_la_preparazione) <= 3
    una_a_testa = divisione.dividi(nomi, 16, None)
    assert len({scelta for (_, fixture), scelta in zip(nomi, una_a_testa)
                if "archivio_con_impronte" in fixture}) == 16


def test_ogni_pezzo_fa_lo_stesso_conto_per_conto_suo():
    conto = ("from prove import divisione, test_divisione_prove as t; "
             "print(divisione.dividi(t._finte(), 16, divisione.leggi()))")
    esiti = {subprocess.run([sys.executable, "-c", conto], cwd=CASA, check=True,
                            capture_output=True, text=True,
                            env={**os.environ, "PYTHONHASHSEED": seme}).stdout
             for seme in ("1", "2", "3")}
    assert len(esiti) == 1


def _pytest(pezzo: str, *argomenti: str) -> str:
    ambiente = {k: v for k, v in os.environ.items() if k != "OFFICINA_PEZZO"}
    if pezzo:
        ambiente["OFFICINA_PEZZO"] = pezzo
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *argomenti],
        cwd=CASA, env=ambiente, check=True, capture_output=True, text=True).stdout


def test_pytest_vero_spartisce_le_prove_senza_perderne(tmp_path):
    file = ("prove/test_quanti_pezzi.py", "prove/test_divisione_prove.py",
            "--collect-only", f"--basetemp={tmp_path / 'b'}")

    def raccolte(pezzo):
        return [riga for riga in _pytest(pezzo, *file).splitlines()
                if "::" in riga and not riga.startswith("@")]

    tutte = raccolte("")
    pezzi = [raccolte(f"{numero}/3") for numero in (1, 2, 3)]
    assert tutte and sorted(n for pezzo in pezzi for n in pezzo) == sorted(tutte)


def test_i_tempi_scritti_dalle_prove_rifanno_il_file(tmp_path):
    detto = _pytest("1/1", "prove/test_quanti_pezzi.py", f"--basetemp={tmp_path / 'b'}")
    registro = tmp_path / "pezzo.txt"
    registro.write_text("".join(f"2026-01-01T00:00:00.0000000Z {riga}\n"
                                for riga in detto.splitlines()), encoding="utf-8")
    uscita = tmp_path / "durate.json"
    assert durate_prove.main([str(registro), "--uscita", str(uscita)]) == 0
    assert divisione.leggi(uscita)["tipico"] > 0


def test_dai_registri_di_tutti_i_pezzi_escono_le_lente_e_il_tempo_tipico(tmp_path):
    primo, secondo = tmp_path / "1.txt", tmp_path / "2.txt"
    primo.write_text("Z @totale 1/2 11 30.00\nZ @preparazione 20.00 comune\n"
                     "Z @durata 25.00 a.py::lenta\nZ @durata 0.30 a.py::svelta\n",
                     encoding="utf-8")
    secondo.write_text("Z @totale 2/2 10 4.00\nZ @preparazione 22.00 comune\n", encoding="utf-8")
    uscita = tmp_path / "durate.json"
    assert durate_prove.main([str(primo), str(secondo), "--uscita", str(uscita)]) == 0
    assert json.loads(uscita.read_text(encoding="utf-8")) == {
        "tipico": 0.45, "preparazioni": {"comune": 21.0}, "prove": {"a.py::lenta": 25.0}}


@pytest.mark.parametrize("righe", ["", "@totale 1/2 3 1.00\n",
                                   "@totale 1/1 3 1.00\n@totale 1/2 3 1.00\n"])
def test_con_registri_a_meta_il_file_resta_com_era(tmp_path, righe):
    registro, uscita = tmp_path / "r.txt", tmp_path / "durate.json"
    registro.write_text(righe, encoding="utf-8")
    uscita.write_text("prima", encoding="utf-8")
    assert durate_prove.main([str(registro), "--uscita", str(uscita)]) == 1
    assert uscita.read_text(encoding="utf-8") == "prima"


@pytest.mark.parametrize("ambito, nodo, nome", [("module", "prove/a.py", "a.py::attrezzo"),
                                                ("session", "", "attrezzo")])
def test_la_preparazione_condivisa_non_conta_nella_prova_che_la_paga(ambito, nodo, nome):
    cronometro = divisione.Cronometro("1/1")
    cronometro.pytest_runtest_logstart("prove/a.py::test_b")
    attesa = cronometro.pytest_fixture_setup(
        SimpleNamespace(argname="attrezzo", scope=ambito),
        SimpleNamespace(node=SimpleNamespace(nodeid=nodo)))
    next(attesa)
    next(attesa, None)
    cronometro.fase("prove/a.py::test_b", cronometro.preparazioni[nome] + 2.0)
    assert cronometro.prove["a.py::test_b"] == pytest.approx(2.0)


def test_si_cronometrano_anche_le_preparazioni_di_tutta_la_corsa(tmp_path):
    (tmp_path / "dentro").mkdir()
    (tmp_path / "dentro" / "conftest.py").write_text(
        "import time\n\nimport pytest\n\nfrom prove import divisione\n\n\n"
        "def pytest_configure(config):\n"
        "    config.pluginmanager.register(divisione.Cronometro('1/1'), 'conta')\n\n\n"
        "@pytest.fixture(scope='session')\ndef lenta():\n    time.sleep(0.4)\n",
        encoding="utf-8")
    (tmp_path / "dentro" / "test_a.py").write_text("def test_a(lenta):\n    pass\n",
                                                   encoding="utf-8")
    ambiente = {**os.environ, "PYTHONPATH": str(CASA)}
    ambiente.pop("OFFICINA_PEZZO", None)
    detto = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "dentro",
         f"--rootdir={tmp_path}", f"--basetemp={tmp_path / 'b'}"],
        cwd=tmp_path, env=ambiente, check=True, capture_output=True, text=True).stdout
    assert "@preparazione 0.4" in detto and " lenta" in detto
