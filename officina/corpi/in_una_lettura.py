from __future__ import annotations

from collections.abc import Callable

from officina import registro
from officina.archivio.database import tutti
from officina.corpi import oggetti as oggetti_lavoro
from officina.corpi import oggetti_imparati
from officina.corpi import parti as parti_lavoro
from officina.descrittori import torcia
from officina.errori import DaRifare
from officina.modello import oggetti, parti

GUASTI_DI_FILA = 3


class _ConSoglia:

    def __init__(self, separatore, soglia: float):
        self.separatore = separatore
        self.soglia = soglia

    def cerca(self, immagine, parole):
        return self.separatore.cerca(immagine, parole, self.soglia)

    def cerca_con_sagome(self, immagine, parole):
        return self.separatore.cerca_con_sagome(immagine, parole, self.soglia)


class DiUnoScatto:

    def __init__(self, insieme: InUnaLettura, scatto_id: int, e_video: bool,
                 parole_parti: dict[int, str], parole_oggetti: dict[int, str]):
        self.insieme = insieme
        self.scatto_id = scatto_id
        self.e_video = e_video
        self.parole_parti = parole_parti
        self.parole_oggetti = parole_oggetti
        self.parti: dict[int, list] = {chiave: [] for chiave in parole_parti}
        self.oggetti: dict[int, list] = {chiave: [] for chiave in parole_oggetti}
        self.cercati_le_parti: set[int] = set()
        self.intero = True
        self.risparmiate = 0

    def guarda(self, numero: int, immagine, ci_sono_corpi: bool) -> None:
        if not self.intero:
            return
        try:
            pezzo = [(None, (numero, immagine))]
            if self.parti and (ci_sono_corpi or not self.e_video):
                trovate = self.insieme.parti.cerca(
                    list(self.parti), self.parole_parti, pezzo)
                for chiave, voci in trovate.items():
                    self.parti[chiave].extend(voci)
                self.cercati_le_parti.add(numero)
                self.risparmiate += 1
            if self.oggetti:
                trovati = self.insieme.oggetti.cerca(
                    list(self.oggetti), self.parole_oggetti, pezzo)
                for chiave, voci in trovati.items():
                    self.oggetti[chiave].extend(voci)
                self.risparmiate += 1
        except DaRifare:
            self.intero = False
        except Exception as guasto:          # noqa: BLE001
            self.intero = False
            self.insieme.rotto(guasto)

    def salva(self, connessione, file_id: int | None) -> None:
        if not self.intero:
            return
        if self.parti and self._stessi_fotogrammi(connessione):
            self.insieme.parti.salva_trovate(connessione, self.scatto_id, file_id,
                                             list(self.parti), self.parole_parti, self.parti)
        if self.oggetti:
            self.insieme.oggetti.salva_trovati(
                connessione, self.scatto_id, file_id, list(self.oggetti),
                self.parole_oggetti, self.oggetti)

    def _stessi_fotogrammi(self, connessione) -> bool:
        if not self.e_video:
            return True
        return self.cercati_le_parti == {riga["fotogramma"] for riga in tutti(
            connessione,
            "SELECT DISTINCT c.fotogramma FROM corpi c JOIN impronte i "
            "ON i.scatto_id = c.scatto_id AND i.fotogramma = c.fotogramma "
            "AND i.inquadratura = 'intera' WHERE c.scatto_id = ?", self.scatto_id)}


class InUnaLettura:

    def __init__(self, archivio, separatore, fermato: Callable[[], bool]):
        self.archivio = archivio
        self.parti = parti_lavoro.Passata(
            archivio, _ConSoglia(separatore, parti_lavoro.SICUREZZA_MINIMA), fermato)
        self.oggetti = oggetti_lavoro.Passata(
            archivio, _ConSoglia(separatore, oggetti.SICUREZZA_SALVATA), fermato)
        self._guasti = 0
        self.conti = {"letture di SAM risparmiate": 0, "scatti rimandati ai passi dopo": 0}

    def di(self, scatto_id: int, e_video: bool) -> DiUnoScatto | None:
        if self._guasti >= GUASTI_DI_FILA:
            return None
        with self.archivio.lettura() as connessione:
            parole_parti = {voce["id"]: voce["parola"] for voce in parti.elenco(connessione)}
            parole_oggetti = {}
            if not oggetti_imparati.esistono(connessione):
                cercati = oggetti.cercati(connessione)
                parole_oggetti = {chiave: cercati[chiave]
                                  for chiave in oggetti.da_fare_su(connessione, scatto_id)
                                  if chiave in cercati}
        if not parole_parti and not parole_oggetti:
            return None
        return DiUnoScatto(self, scatto_id, e_video, parole_parti, parole_oggetti)

    def rotto(self, guasto: Exception) -> None:
        self._guasti += 1
        self.conti["scatti rimandati ai passi dopo"] += 1
        motivo = f"rimandati per {registro.tipo_di(guasto)}"
        self.conti[motivo] = self.conti.get(motivo, 0) + 1
        if torcia.memoria_finita(guasto):
            torcia.libera()
        registro.avviso("corpi.parole_rimandate", **registro.dove_si_e_rotto(guasto))

    def riuscito(self, risparmiate: int = 0) -> None:
        self._guasti = 0
        self.conti["letture di SAM risparmiate"] += risparmiate


__all__ = ["DiUnoScatto", "InUnaLettura"]
