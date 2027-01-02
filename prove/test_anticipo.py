from __future__ import annotations

import threading
import time

import pytest

from officina import anticipo


def test_stesso_ordine_e_stessi_elementi():
    assert list(anticipo.avanti(range(50))) == list(range(50))


def test_vuoto():
    assert list(anticipo.avanti([])) == []


def test_mentre_si_lavora_il_prossimo_si_prepara_gia():
    letti: list[int] = []

    def lenta():
        for numero in range(4):
            time.sleep(0.05)
            letti.append(numero)
            yield numero

    partito = time.monotonic()
    for numero in anticipo.avanti(lenta()):
        time.sleep(0.05)
    durata = time.monotonic() - partito
    assert durata < 0.35


def test_mai_piu_di_uno_avanti():
    letti: list[int] = []

    def sorgente():
        for numero in range(10):
            letti.append(numero)
            yield numero

    flusso = anticipo.avanti(sorgente())
    for numero in flusso:
        time.sleep(0.01)
        assert len(letti) <= numero + 2
        if numero == 3:
            break
    flusso.close()
    assert letti == [0, 1, 2, 3, 4]


def test_si_legge_in_un_altro_filo():
    fili: list[str] = []

    def sorgente():
        for numero in range(3):
            fili.append(threading.current_thread().name)
            yield numero

    list(anticipo.avanti(sorgente(), "prova-legge"))
    assert all(nome.startswith("prova-legge") for nome in fili)


def test_un_guasto_arriva_a_chi_usa():
    def sorgente():
        yield 1
        raise ValueError("rotto")

    flusso = anticipo.avanti(sorgente())
    assert next(flusso) == 1
    with pytest.raises(ValueError):
        next(flusso)


def test_chiudere_chiude_anche_la_sorgente():
    chiusa = threading.Event()

    def sorgente():
        try:
            for numero in range(100):
                yield numero
        finally:
            chiusa.set()

    flusso = anticipo.avanti(sorgente())
    next(flusso)
    flusso.close()
    assert chiusa.is_set()


def test_i_volti_leggono_la_foto_dopo_mentre_la_scheda_lavora(archivio_pieno, monkeypatch):
    from officina.volti import motore
    from prove.test_volti_in_fretta import UnaFaccia

    letture: list[str] = []
    sguardi: list[str] = []
    vera = motore.lettura.copia_di_lavoro

    def leggi(*argomenti, **parole):
        letture.append(threading.current_thread().name)
        return vera(*argomenti, **parole)

    class Spia(UnaFaccia):
        def guarda(self, immagine):
            sguardi.append(threading.current_thread().name)
            return super().guarda(immagine)

    monkeypatch.setattr(motore.lettura, "copia_di_lavoro", leggi)
    fatto = motore.Passata(archivio_pieno, rilevatore=Spia(), intensita=100).esegui()
    assert fatto.fatti >= 2 and len(letture) >= 2
    assert all(nome.startswith("volti-legge") for nome in letture)
    assert all(not nome.startswith("volti-legge") for nome in sguardi)
    assert fatto.volti == len(sguardi)


def _letture_finte(guasti=None, lento=0.0):
    guasti = guasti or {}
    aperte: list = []

    def leggi(chiave):
        if guasti.get(chiave) == "subito":
            raise ValueError(f"rotto {chiave}")
        genere = "video" if chiave % 3 == 0 else "immagine"

        def pezzi():
            aperte.append(chiave)
            for numero in range(3 if genere == "video" else 1):
                time.sleep(lento)
                if guasti.get(chiave) == "a_meta" and numero == 1:
                    raise ValueError(f"a meta {chiave}")
                yield (chiave, numero)

        return {"genere": genere, "id": chiave}, pezzi()

    return leggi, aperte


def _tutto(letture, chiavi):
    visto = []
    for chiave in chiavi:
        try:
            for testa, pezzo in letture.di(chiave):
                visto.append((testa["id"], pezzo))
        except ValueError as errore:
            visto.append((chiave, str(errore)))
    letture.close()
    return visto


@pytest.mark.parametrize("insieme", [2, 3, 5])
@pytest.mark.parametrize("guasti", [{}, {4: "subito"}, {6: "a_meta", 2: "subito"}])
def test_insieme_da_le_stesse_cose_nello_stesso_ordine(insieme, guasti):
    chiavi = list(range(1, 14))
    leggi, _ = _letture_finte(guasti)
    da_soli = _tutto(anticipo.Letture(chiavi, leggi, lambda: False), chiavi)
    leggi, _ = _letture_finte(guasti)
    insieme_ = _tutto(anticipo.Letture(chiavi, leggi, lambda: False, insieme=insieme,
                                       tutto_subito=lambda t: t["genere"] == "immagine"),
                      chiavi)
    assert insieme_ == da_soli


def test_le_foto_si_aprono_davvero_insieme():
    chiavi = [1, 2, 4, 5, 7, 8]
    leggi, _ = _letture_finte(lento=0.1)
    letture = anticipo.Letture(chiavi, leggi, lambda: False, insieme=3,
                               tutto_subito=lambda t: t["genere"] == "immagine")
    partito = time.monotonic()
    _tutto(letture, chiavi)
    assert time.monotonic() - partito < 0.45


def test_insieme_non_va_oltre_la_finestra():
    chiavi = list(range(1, 30))
    leggi, aperte = _letture_finte()
    letture = anticipo.Letture(chiavi, leggi, lambda: False, insieme=2,
                               tutto_subito=lambda t: True)
    for testa, _pezzo in letture.di(1):
        assert testa["id"] == 1
    time.sleep(0.05)
    assert len(aperte) <= 4
    letture.close()


def test_insieme_si_ferma_quando_si_ferma():
    fermo = threading.Event()
    chiavi = list(range(1, 30))
    leggi, aperte = _letture_finte()
    letture = anticipo.Letture(chiavi, leggi, fermo.is_set, insieme=3,
                               tutto_subito=lambda t: True)
    list(letture.di(1))
    fermo.set()
    with pytest.raises(anticipo.Esaurite):
        for chiave in chiavi[1:]:
            list(letture.di(chiave))
    letture.close()
    assert len(aperte) <= 6


def test_insieme_scartare_salta_il_resto_del_video():
    chiavi = [3, 4]
    leggi, _ = _letture_finte()
    letture = anticipo.Letture(chiavi, leggi, lambda: False, insieme=2,
                               tutto_subito=lambda t: t["genere"] == "immagine")
    pezzi = letture.di(3)
    next(pezzi)
    letture.scarta(3, pezzi)
    assert [p for _, p in letture.di(4)] == [(4, 0)]
    letture.close()


class _Peso:

    def __init__(self, nome, byte):
        self.nome = nome
        self.nbytes = byte


def test_il_deposito_non_supera_il_suo_tetto_e_non_cambia_l_ordine():
    mega = 1024 ** 2
    vivi = []
    massimo = [0]
    lucchetto = threading.Lock()

    def leggi(chiave):
        def pezzi():
            for numero in range(6 if chiave % 4 == 0 else 1):
                with lucchetto:
                    vivi.append((chiave, numero))
                    massimo[0] = max(massimo[0], len(vivi))
                yield _Peso((chiave, numero), 10 * mega)
        return chiave, pezzi()

    chiavi = list(range(1, 25))
    letture = anticipo.Letture(chiavi, leggi, lambda: False, insieme=3,
                               tutto_subito=lambda testa: testa % 4 != 0,
                               finestra=24, tetto=50 * mega)
    visti = []
    for chiave in chiavi:
        for _, pezzo in letture.di(chiave):
            time.sleep(0.002)
            visti.append(pezzo.nome)
            with lucchetto:
                vivi.remove(pezzo.nome)
    letture.close()
    assert visti == [(c, n) for c in chiavi for n in range(6 if c % 4 == 0 else 1)]
    assert 3 < massimo[0] <= 5 + 3 + 3


def test_il_video_dopo_si_apre_gia_mentre_si_lavora_la_foto():
    aperti = threading.Event()

    def leggi(chiave):
        def pezzi():
            if chiave == 2:
                aperti.set()
            yield chiave
        return chiave, pezzi()

    letture = anticipo.Letture([1, 2], leggi, lambda: False, insieme=2,
                               tutto_subito=lambda testa: testa == 1)
    for testa, _ in letture.di(1):
        assert testa == 1 and aperti.wait(3)
    letture.close()


@pytest.mark.parametrize("seme", range(12))
def test_il_deposito_non_si_blocca_mai(seme):
    import random

    caso = random.Random(seme)
    chiavi = list(range(60))
    video = {c for c in chiavi if caso.random() < 0.4}
    rotti = {c for c in chiavi if caso.random() < 0.1}
    da_scartare = {c for c in chiavi if caso.random() < 0.15}
    attese = {c: caso.random() * 0.002 for c in chiavi}

    def leggi(chiave):
        time.sleep(attese[chiave])

        def pezzi():
            for numero in range(7 if chiave in video else 1):
                yield _Peso((chiave, numero), 5_000_000)
            if chiave in rotti:
                raise ValueError("rotto")
        return chiave, pezzi()

    letture = anticipo.Letture(chiavi, leggi, lambda: False,
                               insieme=caso.choice([1, 2, 3, 5]),
                               tutto_subito=lambda testa: testa not in video,
                               finestra=caso.choice([2, 8, 24]),
                               tetto=caso.choice([1, 12_000_000, 40_000_000]))
    esito = []

    def usa():
        for chiave in chiavi:
            pezzi = letture.di(chiave)
            suoi = []
            try:
                for _, pezzo in pezzi:
                    suoi.append(pezzo.nome[1])
                    if chiave in da_scartare:
                        letture.scarta(chiave, pezzi)
                        break
            except ValueError:
                suoi.append("rotto")
            esito.append(suoi)
        letture.close()

    filo = threading.Thread(target=usa, daemon=True)
    filo.start()
    filo.join(20)
    assert not filo.is_alive()
    assert esito == [[0] if c in da_scartare else
                     list(range(7 if c in video else 1)) + (["rotto"] if c in rotti else [])
                     for c in chiavi]


def test_chiudere_a_meta_libera_tutti_i_fili():
    chiusi = []

    def leggi(chiave):
        def pezzi():
            try:
                while True:
                    yield _Peso(chiave, 5_000_000)
            finally:
                chiusi.append(chiave)
        return chiave, pezzi()

    letture = anticipo.Letture(range(9), leggi, lambda: False, "prova-chiude", insieme=3,
                               tutto_subito=lambda testa: testa % 2 == 1, tetto=20_000_000)
    next(letture.di(0))
    letture.close()
    assert not [f for f in threading.enumerate() if f.name.startswith("prova-chiude")]
    assert 0 in chiusi


def test_quanto_pesa_un_pezzo():
    from PIL import Image

    assert anticipo.quanto_pesa((3, Image.new("RGB", (10, 20)), Image.new("L", (5, 5)))) == 625
    assert anticipo.DEPOSITO_MINIMO <= anticipo.spazio_in_ram() <= anticipo.DEPOSITO_MASSIMO


def test_se_un_filo_del_deposito_muore_chi_aspetta_lo_sa():
    def fermato():
        raise OSError("rotto")

    letture = anticipo.Letture([1, 2], lambda c: (c, iter([c])), fermato, insieme=2,
                               tutto_subito=lambda testa: True)
    with pytest.raises(OSError):
        list(letture.di(1))
    letture.close()


def test_un_video_interrotto_di_colpo_non_sembra_finito():
    def leggi(chiave):
        def pezzi():
            yield 1
            raise SystemExit("colpo")
        return chiave, pezzi()

    letture = anticipo.Letture([1], leggi, lambda: False, insieme=2,
                               tutto_subito=lambda testa: False)
    with pytest.raises(SystemExit):
        list(letture.di(1))
    letture.close()
