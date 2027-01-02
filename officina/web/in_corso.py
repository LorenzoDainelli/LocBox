from __future__ import annotations

import sqlite3
import threading
import time

from officina import registro
from officina.archivio import accesso
from officina.errori import ErroreOfficina
from officina.web import coda_ritocco, lavori, prova_sul_video
from officina.web import miglioramento as miglioramento_web

IN_FILA = "in fila per la scheda video"
IN_PAUSA = "in pausa"
RICONTA_OGNI = 10.0

NOMI_IA = {"impronte": "Impronte", "volti": "Volti", "corpi": "Corpi", "scritte": "Scritte"}


class Quota:

    def __init__(self) -> None:
        self._lucchetto = threading.Lock()
        self._totale = 0.0
        self._resta = 0.0

    def segna(self, resta: float, quota_di_uno: float = 0.0, scarto: float = 0.0) -> int:
        with self._lucchetto:
            if not self._totale:
                self._totale = resta
            elif resta > self._resta + scarto:
                self._totale += resta - self._resta
            self._resta = resta
            if not self._totale:
                return 0
            return limita(100 * (self._totale - resta + quota_di_uno) / self._totale)

    def azzera(self) -> None:
        with self._lucchetto:
            self._totale = self._resta = 0.0


class Fila:

    def __init__(self) -> None:
        self.quota = Quota()
        self._letto = (0.0, None)
        self._a_secondi: bool | None = None

    def azzera(self) -> None:
        self.quota.azzera()
        self._letto = (0.0, None)
        self._a_secondi = None

    def leggi(self, conta) -> tuple[float | None, int]:
        quando, valore = self._letto
        if valore is None or time.monotonic() - quando >= RICONTA_OGNI:
            valore = conta()
            self._letto = (time.monotonic(), valore)
        return valore

    def percento(self, secondi: float | None, quanti: int, di_uno: float) -> int:
        a_secondi = secondi is not None
        if a_secondi is not self._a_secondi:
            self.quota.azzera()
            self._a_secondi = a_secondi
        if a_secondi:
            return self.quota.segna(secondi, scarto=1.0)
        return self.quota.segna(quanti, di_uno)


_miglioramento = Fila()
_modifica = Fila()


class Pesi:

    def __init__(self) -> None:
        self._di: dict[str, int] = {}

    def di(self, scelti: list[str], conta) -> dict[str, int]:
        if set(scelti) - set(self._di):
            nuovi = conta()
            self._di = {k: self._di.get(k) or max(1, int(nuovi.get(k) or 0)) for k in scelti}
        return {k: self._di[k] for k in scelti}

    def azzera(self) -> None:
        self._di = {}


_pesi_ia = Pesi()


def limita(valore: float) -> int:
    return max(0, min(99, int(valore)))


def _parte(numeri: dict) -> float:
    return max(0.0, min(1.0, float(numeri.get("percento") or 0) / 100))


def _uno(nome: str, dove: str, lavoro, percento: int | None, detto: str = "") -> dict:
    numeri = lavoro.numeri
    aspetta = bool(numeri.get("in_attesa_della_scheda"))
    return {"nome": nome, "dove": dove, "percento": percento,
            "detto": IN_FILA if aspetta else detto,
            "scheda": lavori.turno.chi is lavoro, "aspetta": aspetta}


def _quale_di(quale: int, quanti: int) -> str:
    return f"{quale} di {quanti}" if quanti > 1 else ""


def intelligenza(lavoro) -> dict | None:
    from officina.web.strade import comune
    from officina.web.strade import intelligenza as strada

    if not lavoro.sta_lavorando:
        _pesi_ia.azzera()
        return None
    scelti = [chiave for chiave in strada.IA_IN_FILA if chiave in comune.fila_ia["scelti"]]
    adesso = comune.fila_ia["adesso"]
    if adesso not in scelti:
        return _uno("Intelligenza artificiale", "/intelligenza", lavoro, 0)
    posto = scelti.index(adesso)
    numeri = strada.come_va_la_fila_ia()["lavori"][adesso]
    pesi = _pesi_ia.di(scelti, lambda: strada.quanti_mancano_ia(accesso.aperto()))
    fatto = sum(pesi[k] for k in scelti[:posto]) + pesi[adesso] * _parte(numeri)
    detto = " · ".join(filter(None, (NOMI_IA[adesso], _quale_di(posto + 1, len(scelti)))))
    return _uno("Intelligenza artificiale", "/intelligenza", lavoro,
                limita(100 * fatto / sum(pesi.values())), detto)


def miglioramento() -> dict | None:
    miglioratore = getattr(miglioramento_web, "_miglioratore", None)
    if miglioratore is None or not miglioratore.lavoro.sta_lavorando:
        _miglioramento.azzera()
        return None

    def conta() -> tuple[float | None, int]:
        from officina.miglioria import coda

        archivio = accesso.aperto()
        with archivio.lettura() as connessione:
            conti = coda.conteggi(connessione)
            manca = miglioramento_web.quanto_manca(archivio, connessione) or {}
        return (None if manca.get("incompleta") else manca.get("secondi"),
                conti[coda.IN_CODA] + conti[coda.IN_LAVORO])

    secondi, quanti = _miglioramento.leggi(conta)
    return _uno("Miglioramento", "/miglioramento", miglioratore.lavoro,
                _miglioramento.percento(secondi, quanti, _parte(miglioratore.lavoro.numeri)),
                f"ne restano {quanti}" if quanti > 1 else "")


def modifica() -> dict | None:
    lavoro = coda_ritocco.il_lavoro()
    if lavoro is None or not lavoro.sta_lavorando:
        _modifica.azzera()
        return None

    def conta() -> tuple[None, int]:
        from officina.ritocco import coda

        with accesso.aperto().lettura() as connessione:
            conti = coda.conteggi(connessione)
        return None, conti[coda.IN_CODA] + conti[coda.IN_LAVORO]

    _, quanti = _modifica.leggi(conta)
    return _uno("Modifica", "/ritocco", lavoro,
                _modifica.percento(None, quanti, _parte(lavoro.numeri)),
                f"ne restano {quanti}" if quanti > 1 else "")


def prova() -> dict | None:
    questa = prova_sul_video._prova
    if questa is None or not questa.lavoro.sta_lavorando:
        return None
    stato, fila = questa.lavoro.come_va(), questa._la_coda()
    quanti = max(1, fila["totale"])
    fatte = min(max(0, fila["numero"] - 1), quanti - 1)
    detto = " · ".join(filter(None, (
        _quale_di(fatte + 1, quanti), IN_PAUSA if stato.get("in_pausa") else "")))
    return _uno("Prova sul video", "/prova-sul-video", questa.lavoro,
                limita((100 * fatte + float(stato.get("tutto") or 0)) / quanti), detto)


def _semplici() -> list[tuple[str, str, object]]:
    from officina.web.strade import banco_prove, gara_oggetti, stampa

    trovati = [("Gara di «Togli»", "/banco-prove#gare", coda_ritocco._gara),
               ("Modelli per «Togli»", "/banco-prove#gare", coda_ritocco._scaricatore),
               ("Gara degli oggetti", "/gara-oggetti", gara_oggetti._gara),
               ("Stampa veloce", "/stampa", stampa._stampa)]
    fuori = [(nome, dove, chi.lavoro) for nome, dove, chi in trovati if chi is not None]
    fuori.append(("Copie da rimpicciolire", "/stato", banco_prove.lavoro_copie))
    return fuori


def semplici() -> list[dict]:
    fuori = []
    for nome, dove, lavoro in _semplici():
        if lavoro.sta_lavorando:
            numeri = lavoro.come_va()
            fuori.append(_uno(nome, dove, lavoro, numeri.get("tutto", numeri.get("percento"))))
    return fuori


def _provato(fai, *argomenti):
    try:
        return fai(*argomenti)
    except (ErroreOfficina, sqlite3.Error, OSError, LookupError, TypeError, ValueError,
            AttributeError) as guasto:
        registro.avviso("in_corso.non_letto", **registro.dove_si_e_rotto(guasto))
        return None


def lunghi(lavoro_ia) -> list[dict]:
    fuori = [_provato(intelligenza, lavoro_ia), _provato(miglioramento),
             _provato(modifica), _provato(prova)]
    return [uno for uno in (*fuori, *(_provato(semplici) or [])) if uno is not None]


def in_ordine(tutti: list[dict]) -> list[dict]:
    return sorted(tutti, key=lambda uno: (bool(uno.get("aspetta")), not uno.get("scheda")))
