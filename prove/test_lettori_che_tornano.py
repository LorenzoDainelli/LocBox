from __future__ import annotations

import threading


def _in_un_filo(lavoro) -> None:
    filo = threading.Thread(target=lavoro)
    filo.start()
    filo.join()


def test_i_fili_che_finiscono_non_lasciano_lettori_aperti(archivio):
    def legge():
        with archivio.lettura() as connessione:
            assert connessione.execute("SELECT 1 AS uno").fetchone()["uno"] == 1

    for _ in range(25):
        _in_un_filo(legge)
    assert archivio.quanti_lettori() == 1


def test_due_letture_insieme_hanno_due_lettori(archivio):
    dentro, basta = threading.Event(), threading.Event()
    visti = []

    def tiene():
        with archivio.lettura() as connessione:
            visti.append(connessione)
            dentro.set()
            basta.wait(10)

    filo = threading.Thread(target=tiene)
    filo.start()
    assert dentro.wait(10)

    def legge():
        with archivio.lettura() as connessione:
            visti.append(connessione)

    _in_un_filo(legge)
    basta.set()
    filo.join()
    assert visti[0] is not visti[1]
    assert archivio.quanti_lettori() == 2


def test_una_lettura_dentro_l_altra_usa_lo_stesso_lettore(archivio):
    visti = []

    def legge():
        with archivio.lettura() as fuori, archivio.lettura() as interna:
            visti.append(fuori is interna)
        with archivio.lettura():
            pass

    _in_un_filo(legge)
    assert visti == [True]
    assert archivio.quanti_lettori() == 1
