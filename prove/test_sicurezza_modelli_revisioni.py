from __future__ import annotations

import hashlib
import sys
import types
from pathlib import Path

import pytest

from officina.descrittori import scaricamento
from officina.descrittori.grandi import Dinov3, Siglip2
from officina.parole import SCHEDA as QWEN
from prove import impronte_vuote

senza_impronte_vere = impronte_vuote.senza_impronte_vere


def _sha(dati: bytes) -> str:
    return hashlib.sha256(dati).hexdigest()


def _hub_finto(monkeypatch, cosa_scrive: dict[str, bytes]):
    chiamate: list[dict] = []

    def snapshot_download(repo_id, local_dir, **altri):
        chiamate.append({"repo_id": repo_id, **altri})
        cartella = Path(local_dir)
        cartella.mkdir(parents=True, exist_ok=True)
        for nome, contenuto in cosa_scrive.items():
            (cartella / nome).write_bytes(contenuto)

    finta = types.ModuleType("huggingface_hub")
    finta.snapshot_download = snapshot_download
    monkeypatch.setitem(sys.modules, "huggingface_hub", finta)
    return chiamate


SCHEDE = (Dinov3.scheda, Siglip2.scheda, QWEN)


def test_ogni_scheda_scaricabile_ha_la_sua_riga_per_la_revisione_e_per_le_impronte():
    for carta in SCHEDE:
        assert carta.identificatore in scaricamento.REVISIONI, carta.nome
        assert carta.identificatore in scaricamento.IMPRONTE_NOTE, carta.nome


def test_senza_revisione_si_scarica_come_prima(tmp_path, monkeypatch):
    chiamate = _hub_finto(monkeypatch, {"config.json": b"{}", "model.safetensors": b"x"})
    monkeypatch.setattr(scaricamento, "REVISIONI", {})
    scaricamento.scarica(Dinov3.scheda, tmp_path)
    assert "revision" not in chiamate[0]


def test_con_la_revisione_la_si_chiede_a_snapshot_download(tmp_path, monkeypatch):
    chiamate = _hub_finto(monkeypatch, {"config.json": b"{}", "model.safetensors": b"x"})
    monkeypatch.setattr(scaricamento, "REVISIONI",
                        {Dinov3.scheda.identificatore: "d" * 40})
    scaricamento.scarica(Dinov3.scheda, tmp_path)
    assert chiamate[0]["revision"] == "d" * 40
    assert chiamate[0]["repo_id"] == Dinov3.scheda.identificatore


def test_un_file_con_l_impronta_giusta_passa(tmp_path, monkeypatch):
    _hub_finto(monkeypatch, {"config.json": b"{}", "model.safetensors": b"pesi veri"})
    monkeypatch.setattr(scaricamento, "IMPRONTE_NOTE", {
        Siglip2.scheda.identificatore: {"model.safetensors": _sha(b"pesi veri")}})
    rapporto = scaricamento.scarica(Siglip2.scheda, tmp_path)
    assert rapporto.file == 2
    assert (tmp_path / "siglip2" / "model.safetensors").read_bytes() == b"pesi veri"


def test_un_file_con_un_altra_impronta_si_butta_e_si_rifiuta(tmp_path, monkeypatch):
    _hub_finto(monkeypatch, {"config.json": b"{}", "model.safetensors": b"pesi di un sosia"})
    monkeypatch.setattr(scaricamento, "IMPRONTE_NOTE", {
        Siglip2.scheda.identificatore: {"model.safetensors": _sha(b"pesi veri")}})
    convertiti = []
    monkeypatch.setattr(scaricamento, "_converti_se_serve",
                        lambda *a, **k: convertiti.append(a))
    with pytest.raises(scaricamento.ScaricamentoFallito) as guasto:
        scaricamento.scarica(Siglip2.scheda, tmp_path)
    assert "non lo tengo" in str(guasto.value) and "model.safetensors" in str(guasto.value)
    casa = tmp_path / "siglip2"
    assert not (casa / "model.safetensors").exists()
    assert not (casa / Siglip2.scheda.prova_che_c_e).exists(), \
        "senza il segno di «scaricato» il programma lo riscarica"
    assert convertiti == [], "il file sospetto non arriva mai alla conversione"
    assert not (casa / scaricamento.SCHEDA_SUL_DISCO).exists()


def test_un_file_atteso_che_manca_si_rifiuta(tmp_path, monkeypatch):
    _hub_finto(monkeypatch, {"config.json": b"{}"})
    monkeypatch.setattr(scaricamento, "IMPRONTE_NOTE", {
        Siglip2.scheda.identificatore: {"model.safetensors": _sha(b"pesi veri")}})
    with pytest.raises(scaricamento.ScaricamentoFallito):
        scaricamento.scarica(Siglip2.scheda, tmp_path)


def test_un_valore_vuoto_non_controlla_niente(tmp_path, monkeypatch):
    _hub_finto(monkeypatch, {"config.json": b"{}", "model.safetensors": b"qualunque"})
    monkeypatch.setattr(scaricamento, "IMPRONTE_NOTE", {
        Siglip2.scheda.identificatore: {"model.safetensors": ""}})
    assert scaricamento.scarica(Siglip2.scheda, tmp_path).file == 2


class HfApiFinta:

    def __init__(self, visti):
        self.visti = visti

    def model_info(self, repo, revision=None, token=None, files_metadata=False):
        self.visti.append((repo, revision))
        return types.SimpleNamespace(sha=revision or "testa-" + repo, siblings=[])



def test_un_modello_arrivato_a_meta_non_risulta_in_casa_e_si_riprende(tmp_path, monkeypatch):

    completo = {"config.json": b"{}", "model.safetensors": b"x"}
    _hub_finto(monkeypatch, {"config.json": b"{}"})
    intera = sys.modules["huggingface_hub"].snapshot_download

    def cade(**altri):
        intera(**altri)
        raise ConnectionError("rete caduta")

    sys.modules["huggingface_hub"].snapshot_download = cade
    with pytest.raises(scaricamento.ScaricamentoFallito):
        scaricamento.scarica(Dinov3.scheda, tmp_path)
    assert not scaricamento.stato(Dinov3.scheda, tmp_path)["in_casa"]
    chiamate = _hub_finto(monkeypatch, completo)
    rapporto = scaricamento.scarica(Dinov3.scheda, tmp_path)
    assert len(chiamate) == 1 and rapporto.file == 2 and not rapporto.gia_c_era
    assert scaricamento.stato(Dinov3.scheda, tmp_path)["in_casa"]
    assert scaricamento.scarica(Dinov3.scheda, tmp_path).gia_c_era and len(chiamate) == 1
