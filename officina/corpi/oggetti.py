from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from officina import anticipo, cronometro, registro
from officina.corpi import parti as parti_lavoro
from officina.corpi import rilevatore as rilevatore_mod
from officina.descrittori import torcia
from officina.errori import DaRifare, ErroreOfficina
from officina.modello import oggetti as elenco

MODELLO = parti_lavoro.MODELLO
VERSIONE = "1"
SCATTI_A_TURNO = parti_lavoro.SCATTI_A_TURNO


FILE_DEI_TEMPI = "tempi-oggetti.json"
ETICHETTE_DEI_TEMPI = {
    "aprire": "aspettare la foto o il fotogramma",
    "cercare": "cercare le parole (SAM 3)",
    "imparati": "oggetti imparati: guardare la foto (DINOv3)",
    "preparare": "preparare gli oggetti imparati",
}


def _posto_dei_tempi(cartella_modelli) -> Path:
    return rilevatore_mod.dove_stanno(cartella_modelli) / FILE_DEI_TEMPI


def tempi_in_dettaglio(cartella_modelli) -> list[str]:
    return cronometro.dettagli(_posto_dei_tempi(cartella_modelli), ETICHETTE_DEI_TEMPI)


@dataclass
class Avanzamento:
    fatti: int = 0
    saltati: int = 0
    trovati: int = 0
    totale: int = 0
    quadro: int = 0
    quadri: int = 0
    motivi: dict[str, int] = field(default_factory=dict)

    def a_parole(self) -> str:
        return (f"oggetti: {self.trovati} in {self.fatti} scatti · "
                f"saltati {self.saltati}")


def cosa_manca(cartella_modelli: Path) -> str:
    if parti_lavoro.cosa_manca(cartella_modelli):
        return "Per gli oggetti serve SAM 3, che arriva con i modelli del corpo."
    return ""


def apri_il_cercatore(cartella_modelli: Path):
    from officina.corpi.sam3 import Separatore

    casa = Path(cartella_modelli) / parti_lavoro.rilevatore_mod.NOME / (
        parti_lavoro.rilevatore_mod.CARTELLA_SAM3)
    return Separatore(casa, elenco.SICUREZZA_SALVATA)


def quadri_di(archivio, scatto_id: int):
    return parti_lavoro.quadri_di(archivio, scatto_id, solo_con_corpi=False)


def unisci(visti: list) -> list:
    tenuti: list = []
    for voce in sorted(visti, key=lambda v: -v[1]):
        if all(elenco.sovrapposti(voce[0], altra[0]) < elenco.STESSO_OGGETTO
               for altra in tenuti):
            tenuti.append(voce)
    return tenuti


class Passata:

    def __init__(self, archivio, cercatore=None,
                 fermato: Callable[[], bool] | None = None, descrittore=None, carta=None):
        self.archivio = archivio
        self._cercatore = cercatore
        self._descrittore = descrittore
        self._carta = carta
        self._descrittore_mio = False
        self._imparati: dict = {}
        self.avanzamento = Avanzamento()
        self._fermati = threading.Event()
        self._fuori = fermato
        self._saltati: set[int] = set()
        self._cron = None
        self._segna = cronometro.OgniTanto(None)

    @property
    def cercatore(self):
        if self._cercatore is None:
            self._cercatore = apri_il_cercatore(self.archivio.dove.modelli)
        return self._cercatore

    def ferma(self) -> None:
        self._fermati.set()

    @property
    def fermata(self) -> bool:
        return self._fermati.is_set() or bool(self._fuori and self._fuori())

    def quanti_mancano(self) -> int:
        with self.archivio.lettura() as connessione:
            return elenco.quanti_mancano(connessione)

    def esegui(self, al_passo: Callable[[Avanzamento], None] | None = None,
               quanti: int | None = None) -> Avanzamento:
        self.avanzamento.totale = self.quanti_mancano()
        if quanti:
            self.avanzamento.totale = min(self.avanzamento.totale, quanti)
        self._segna = cronometro.OgniTanto(al_passo)
        cron = self._cron = cronometro.Cronometro(
            _posto_dei_tempi(self.archivio.dove.modelli) if self.avanzamento.totale else None,
            versione=cronometro.versione_di_adesso())
        cron.comincia()
        try:
            with cron.passo("preparare"):
                self._prova_gli_imparati()
            while not self.fermata:
                resta = SCATTI_A_TURNO
                if quanti:
                    resta = min(resta, quanti - self.avanzamento.fatti
                                - self.avanzamento.saltati)
                if resta <= 0:
                    break
                with self.archivio.lettura() as connessione:
                    gruppo = elenco.da_fare(connessione, resta, tranne=self._saltati)
                    parole = elenco.cercati(connessione)
                if not gruppo:
                    break
                letture = parti_lavoro.letture_di(
                    self, [scatto_id for scatto_id, _ in gruppo], self._leggi, "oggetti-legge")
                try:
                    for scatto_id, da_cercare in gruppo:
                        if self.fermata:
                            break
                        self._fai(scatto_id, [o for o in da_cercare if o in parole],
                                  parole, letture)
                        cron.conti.update(letture.conti)
                        cron.fatti(self.avanzamento.fatti)
                        if al_passo:
                            al_passo(self.avanzamento)
                finally:
                    letture.close()
        finally:
            cron.salva()
            self._cron = None
            if self._descrittore_mio and self._descrittore is not None:
                self._descrittore.chiudi()
            if self._cercatore is not None:
                self._cercatore.spegni()
        registro.evento("oggetti.passata", fatti=self.avanzamento.fatti,
                        trovati=self.avanzamento.trovati, saltati=self.avanzamento.saltati)
        return self.avanzamento

    def _prova_gli_imparati(self) -> None:
        try:
            self._prepara_gli_imparati()
        except (ErroreOfficina, RuntimeError, OSError) as guasto:
            if isinstance(guasto, RuntimeError) and torcia.memoria_finita(guasto):
                torcia.libera()
            registro.avviso("oggetti.imparati_non_pronti", motivo=registro.tipo_di(guasto))
            self._imparati = {}

    def _prepara_gli_imparati(self) -> None:
        from officina.corpi import oggetti_imparati as imp
        from officina.corpi import prova_oggetti_imparati as prova_imp

        if self._carta is None:
            with self.archivio.lettura() as connessione:
                if not imp.esistono(connessione):
                    return
            self._descrittore, self._carta = prova_imp.apri_il_descrittore(self.archivio)
            self._descrittore_mio = self._descrittore is not None
        if self._carta is None:
            return
        with self.archivio.scrittura() as connessione:
            vecchi = imp.da_rimisurare(connessione, self._carta.nome, self._carta.versione)
            for oggetto_id in vecchi:
                imp.spegni(connessione, oggetto_id)
        if not vecchi:
            with self.archivio.scrittura() as connessione:
                self._imparati = imp.accesi(connessione, self._carta.nome, self._carta.versione,
                                            getattr(self._carta, "dimensione", None))
        if not vecchi and not self._imparati:
            return
        self._descrittore.apri()
        for oggetto_id in vecchi:
            if self.fermata:
                return
            try:
                prova_imp.Misuratore(self.archivio, self.cercatore, self._descrittore,
                                     self._carta, fermata=lambda: self.fermata
                                     ).misura_oggetto(oggetto_id)
            except prova_imp.Fermata:
                return
        if vecchi:
            with self.archivio.scrittura() as connessione:
                self._imparati = imp.accesi(connessione, self._carta.nome, self._carta.versione,
                                            getattr(self._carta, "dimensione", None))

    def _riquadri(self, immagine, da_cercare: list[int], parole: dict[int, str]) -> dict:
        from officina.corpi import imparate
        from officina.corpi import oggetti_imparati as imp
        from officina.descrittori import griglia

        qui = {o: m for o, m in self._imparati.items() if o in da_cercare}
        if not qui:
            return {}
        try:
            impronte = imparate.impronte_delle_caselle(self._descrittore, self._carta, immagine)
        except RuntimeError as guasto:
            if not torcia.memoria_finita(guasto):
                raise
            torcia.libera()
            return {}
        caselle = griglia.caselle(immagine.size[0], immagine.size[1], imparate.CASELLE)
        if len(caselle) != len(impronte):
            return {}
        return imp.riquadri_per_sam(qui, parole, impronte, caselle)

    def _fai(self, scatto_id: int, da_cercare: list[int], parole: dict[int, str],
             letture: anticipo.Letture) -> None:
        pezzi = letture.di(scatto_id)
        try:
            trovati = self.cerca(da_cercare, parole, pezzi)
            file_id = letture.testa[0]
        except anticipo.Esaurite:
            self._salta(scatto_id, "fermato")
            return
        except DaRifare as errore:
            letture.scarta(scatto_id, pezzi)
            self._salta(scatto_id, errore.codice)
            return
        except ErroreOfficina as errore:
            letture.scarta(scatto_id, pezzi)
            self._salta(scatto_id, errore.codice or "non_letto")
            self._segna_non_letto(scatto_id, da_cercare)
            return
        except Exception as guasto:          # noqa: BLE001
            letture.scarta(scatto_id, pezzi)
            if torcia.memoria_finita(guasto):
                self._salta(scatto_id, "memoria_finita")
                torcia.libera()
                return
            registro.errore("oggetti.non_cercati", scatto=scatto_id,
                            **registro.dove_si_e_rotto(guasto))
            self._salta(scatto_id, "non_letto")
            self._segna_non_letto(scatto_id, da_cercare)
            return
        with self.archivio.scrittura() as connessione:
            self.salva_trovati(connessione, scatto_id, file_id, da_cercare, parole, trovati)
        self.avanzamento.fatti += 1

    def salva_trovati(self, connessione, scatto_id: int, file_id: int | None,
                      da_cercare: list[int], parole: dict[int, str], trovati) -> None:
        for oggetto_id in da_cercare:
            voce = elenco.uno_solo(connessione, oggetto_id)
            if voce is None or voce["parola"] != parole[oggetto_id]:
                continue
            self.avanzamento.trovati += elenco.salva(
                connessione, scatto_id, file_id, oggetto_id, trovati[oggetto_id],
                MODELLO, VERSIONE)

    def cerca(self, da_cercare: list[int], parole: dict[int, str], pezzi):
        trovati: dict[int, list] = {oggetto_id: [] for oggetto_id in da_cercare}
        sinonimi = {oggetto_id: elenco.parole_di(parole[oggetto_id])
                    for oggetto_id in da_cercare}
        tutte = list(dict.fromkeys(p for lista in sinonimi.values() for p in lista))
        if self._cron is not None:
            self._cron.conti["parole cercate in ogni foto"] = len(tutte)
        for _, (numero, immagine) in self._scorri(pezzi):
            if self.fermata:
                raise DaRifare("Fermato a metà.", codice="fermato")
            with cronometro.passo(self._cron, "imparati"):
                riquadri = self._riquadri(immagine, da_cercare, parole) if self._imparati else {}
            if riquadri:
                esito = self.cercatore.cerca_con_sagome(immagine, tutte, riquadri=riquadri)
            else:
                esito = self.cercatore.cerca_con_sagome(immagine, tutte)
            for oggetto_id in da_cercare:
                visti = [voce for parola in sinonimi[oggetto_id]
                         for voce in esito.get(parola, [])]
                for riquadro, sicurezza, maschera in unisci(visti):
                    trovati[oggetto_id].append((numero, riquadro, sicurezza, maschera))
        return trovati

    def _leggi(self, scatto_id: int):
        file_id, quadri = quadri_di(self.archivio, scatto_id)
        return (file_id, parti_lavoro.quanti_quadri(
            self.archivio, scatto_id, solo_con_corpi=False)), quadri

    def _scorri(self, pezzi):
        cron = self._cron
        if cron is None:
            yield from pezzi
            return
        self.avanzamento.quadro = 0
        for pezzo in cron.scorri(pezzi, "aprire"):
            self.avanzamento.quadri = pezzo[0][1]
            if self.avanzamento.quadri > 1:
                self._segna(self.avanzamento)
            with cron.passo("cercare"):
                yield pezzo
            self.avanzamento.quadro += 1
            cron.conta("fotogrammi")
            cron.fatti(self.avanzamento.fatti)

    def _salta(self, scatto_id: int, codice: str) -> None:
        self._saltati.add(scatto_id)
        self.avanzamento.saltati += 1
        self.avanzamento.motivi[codice] = self.avanzamento.motivi.get(codice, 0) + 1

    def _segna_non_letto(self, scatto_id: int, da_cercare: list[int]) -> None:
        with self.archivio.scrittura() as connessione:
            for oggetto_id in da_cercare:
                if elenco.uno_solo(connessione, oggetto_id) is None:
                    continue
                elenco.segna_non_letto(connessione, scatto_id, oggetto_id, MODELLO, VERSIONE)


def _da_provare(connessione, quanti: int) -> list[int]:
    from officina.archivio.database import tutti

    return [riga["scatto_id"] for riga in tutti(
        connessione,
        "SELECT DISTINCT i.scatto_id FROM impronte i JOIN scatti s ON s.id = i.scatto_id "
        "WHERE i.inquadratura = 'intera' AND s.genere != 'video' "
        "ORDER BY random() LIMIT ?", quanti)]


def prova(archivio, parola: str, quanti: int = 12, cercatore=None) -> list[dict]:
    _nome, parola = elenco.controlla("prova", parola, False)
    with archivio.lettura() as connessione:
        scatti = _da_provare(connessione, quanti)
    mio = cercatore is None
    cercatore = cercatore if cercatore is not None else apri_il_cercatore(
        archivio.dove.modelli)
    fuori = []
    try:
        for scatto_id in scatti:
            try:
                file_id, quadri = quadri_di(archivio, scatto_id)
                for _numero, immagine in quadri:
                    sinonimi = elenco.parole_di(parola)
                    esito = cercatore.cerca(immagine, sinonimi)
                    visti = [voce for una in sinonimi for voce in esito.get(una, [])]
                    fuori.append({"scatto_id": scatto_id, "file_id": file_id, "trovate": [
                        {"riquadro": list(riquadro), "sicurezza": round(sicurezza, 3)}
                        for riquadro, sicurezza in unisci(visti)]})
                    break
            except ErroreOfficina:
                continue
    finally:
        if mio:
            cercatore.spegni()
    return fuori
