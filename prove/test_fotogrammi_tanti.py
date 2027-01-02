import random

import av
import numpy as np
import pytest

from officina.immagini import fotogrammi


def _video(cartella, codec, contenitore, quadri=90, opzioni=None):
    percorso = cartella / f"prova-{codec}.{contenitore}"
    with av.open(str(percorso), "w") as uscita:
        traccia = uscita.add_stream(codec, rate=30)
        traccia.width, traccia.height = 320, 240
        traccia.pix_fmt = "yuv420p"
        if opzioni:
            traccia.options = opzioni
        caso = np.random.default_rng(3)
        fondo = caso.integers(0, 256, (240, 320, 3), dtype=np.uint8)
        for numero in range(quadri):
            punti = np.roll(fondo, numero * 3, axis=1).copy()
            punti[10:40, (numero * 3) % 280:(numero * 3) % 280 + 30] = (numero * 2) % 256
            quadro = av.VideoFrame.from_ndarray(punti, format="rgb24")
            for pacchetto in traccia.encode(quadro):
                uscita.mux(pacchetto)
        for pacchetto in traccia.encode():
            uscita.mux(pacchetto)
    return percorso


def _istanti(percorso):
    with av.open(str(percorso)) as dentro:
        traccia = dentro.streams.video[0]
        base = float(traccia.time_base)
        return sorted(int(q.pts * base * 1000) for q in dentro.decode(traccia))


CASI = [
    ("libx264", "mp4", {"bf": "3", "g": "12"}),
    ("libx264", "mov", {"g": "30"}),
    ("libx265", "mp4", {"x265-params": "keyint=24:bframes=4:log-level=error"}),
    ("mpeg4", "avi", {"g": "10"}),
]


@pytest.mark.parametrize(("codec", "contenitore", "opzioni"), CASI)
@pytest.mark.parametrize(("lato", "corsie"), [(None, 1), (200, 1), (None, 3)])
def test_aprire_una_volta_da_gli_stessi_fotogrammi_di_aprirlo_ogni_volta(
        tmp_path, codec, contenitore, opzioni, lato, corsie):
    percorso = _video(tmp_path, codec, contenitore, opzioni=opzioni)
    istanti = _istanti(percorso)
    caso = random.Random(codec + contenitore)
    scelti = sorted(caso.sample(range(len(istanti)), 25))
    richieste = [(0, None)] + [(n, istanti[n]) for n in scelti] + [(len(istanti) + 5, 99999)]
    mescolate = richieste[:]
    caso.shuffle(mescolate)
    for gruppo in (richieste, mescolate):
        attese = [(n, fotogrammi.uno(percorso, n, i, lato)) for n, i in gruppo]
        avute = list(fotogrammi.tanti(percorso, gruppo, lato, corsie=corsie))
        assert [n for n, _ in avute] == [n for n, _ in attese]
        for (numero, attesa), (_, avuta) in zip(attese, avute, strict=True):
            assert (attesa is None) == (avuta is None), numero
            if attesa is not None:
                assert attesa.size == avuta.size and attesa.mode == avuta.mode
                assert attesa.tobytes() == avuta.tobytes(), numero


def test_se_il_video_non_c_e_ogni_fotogramma_e_vuoto(tmp_path):
    richieste = [(3, 100), (7, 233)]
    assert list(fotogrammi.tanti(tmp_path / "manca.mp4", richieste)) == [(3, None), (7, None)]


def test_nello_stesso_tratto_non_si_riparte_da_capo(tmp_path, monkeypatch):
    percorso = _video(tmp_path, "libx264", "mp4", opzioni={"g": "30", "bf": "2"})
    istanti = _istanti(percorso)
    richieste = [(n, istanti[n]) for n in range(1, 90, 3)]
    attese = [fotogrammi.uno(percorso, n, i, None).tobytes() for n, i in richieste]
    salti = []
    vera = fotogrammi._ViaVia.al

    def al(self, istante):
        prima = self._quadri
        quadro = vera(self, istante)
        salti.append(self._quadri is not prima)
        return quadro

    monkeypatch.setattr(fotogrammi._ViaVia, "al", al)
    avute = [i.tobytes() for _, i in fotogrammi.tanti(percorso, richieste)]
    assert avute == attese
    assert len(salti) == 30 and sum(salti) <= 4


def test_lasciare_a_meta_un_video_a_piu_corsie_chiude_tutto(tmp_path):
    import threading

    percorso = _video(tmp_path, "libx264", "mp4", opzioni={"g": "30"})
    istanti = _istanti(percorso)
    flusso = fotogrammi.tanti(percorso, [(n, istanti[n]) for n in range(1, 60)], corsie=3)
    next(flusso)
    flusso.close()
    assert not [f for f in threading.enumerate() if f.name.startswith("fotogrammi")]
