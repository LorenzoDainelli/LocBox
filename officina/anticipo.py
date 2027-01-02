from __future__ import annotations

import collections
import threading
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor

_FINE = object()
_FINITO = object()

PRONTI_AL_MASSIMO = 24
DEPOSITO_MINIMO = 256 * 1024 ** 2
DEPOSITO_MASSIMO = 4 * 1024 ** 3
QUOTA_DELLA_RAM = 4
PESO_MINIMO = 1024 ** 2
OGNI_QUANTO = 0.2


def avanti(elementi: Iterable, nome: str = "anticipo", quanti: int = 1) -> Iterator:
    sorgente = iter(elementi)

    def prossimo():
        try:
            return next(sorgente)
        except StopIteration:
            return _FINE

    try:
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix=nome) as cucina:
            in_arrivo = collections.deque(cucina.submit(prossimo) for _ in range(quanti))
            try:
                while True:
                    elemento = in_arrivo.popleft().result()
                    if elemento is _FINE:
                        return
                    in_arrivo.append(cucina.submit(prossimo))
                    yield elemento
            finally:
                for altro in in_arrivo:
                    altro.cancel()
    finally:
        chiudi = getattr(sorgente, "close", None)
        if chiudi is not None:
            chiudi()


class Esaurite(Exception):
    pass


class Letture:

    def __init__(self, chiavi: Iterable, leggi: Callable, fermato: Callable[[], bool],
                 nome: str = "anticipo", insieme: int = 1,
                 tutto_subito: Callable[[object], bool] | None = None,
                 finestra: int | None = None, tetto: int | None = None):
        self._leggi = leggi
        self._fermato = fermato
        self._salta = None
        self.testa = None
        self.conti: dict[str, int] = {}
        if tutto_subito is not None and (insieme > 1 or finestra):
            self._flusso = _insieme(list(chiavi), leggi, fermato, nome, insieme,
                                    tutto_subito, lambda: self._salta,
                                    max(insieme, finestra or insieme),
                                    DEPOSITO_MINIMO if tetto is None else tetto,
                                    self.conti)
        else:
            self._flusso = avanti(self._genera(list(chiavi)), nome)

    def _genera(self, chiavi: list):
        for chiave in chiavi:
            if self._fermato():
                return
            testa = None
            try:
                testa, pezzi = self._leggi(chiave)
                try:
                    for pezzo in pezzi:
                        yield chiave, testa, pezzo, None
                        if self._salta == chiave:
                            break
                finally:
                    chiudi = getattr(pezzi, "close", None)
                    if chiudi is not None:
                        chiudi()
            except Exception as errore:          # noqa: BLE001
                yield chiave, testa, _FINITO, errore
                continue
            yield chiave, testa, _FINITO, None

    def di(self, chiave):
        for presa, testa, pezzo, errore in self._flusso:
            if presa != chiave:
                raise RuntimeError(f"letto {presa!r} al posto di {chiave!r}")
            self.testa = testa
            if errore is not None:
                raise errore
            if pezzo is _FINITO:
                return
            yield testa, pezzo
        raise Esaurite()

    def scarta(self, chiave, pezzi) -> None:
        self._salta = chiave
        try:
            for _ in pezzi:
                pass
        except Exception:          # noqa: BLE001
            pass

    def close(self) -> None:
        self._flusso.close()


def quanto_pesa(pezzo) -> int:
    if isinstance(pezzo, (tuple, list)):
        return sum(quanto_pesa(parte) for parte in pezzo)
    byte = getattr(pezzo, "nbytes", None)
    if isinstance(byte, int):
        return byte
    canali = getattr(pezzo, "getbands", None)
    if canali is None:
        return 0
    return pezzo.size[0] * pezzo.size[1] * len(canali())


def spazio_in_ram() -> int:
    try:
        import psutil
    except ImportError:
        return DEPOSITO_MINIMO
    libera = int(psutil.virtual_memory().available)
    return min(DEPOSITO_MASSIMO, max(DEPOSITO_MINIMO, libera // QUOTA_DELLA_RAM))


class _Voce:

    def __init__(self, chiave):
        self.chiave = chiave
        self.testa = None
        self.pezzi: collections.deque = collections.deque()
        self.errore = None
        self.subito = False
        self.finita = False
        self.smetti = False


class _Deposito:

    def __init__(self, chiavi: list, leggi: Callable, fermato: Callable[[], bool],
                 tutto_subito: Callable[[object], bool], finestra: int, tetto: int,
                 conti: dict[str, int]):
        self._chiavi = chiavi
        self._leggi = leggi
        self._fermato = fermato
        self._tutto_subito = tutto_subito
        self._finestra = finestra
        self._tetto = tetto
        self._conti = conti
        self._piu_pieno = 0
        conti.update({"tetto del deposito in MB": tetto // PESO_MINIMO,
                      "deposito al massimo in MB": 0, "già pronti": 0, "da aspettare": 0})
        self._voci: dict[int, _Voce] = {}
        self._prossima = 0
        self._in_uso = 0
        self._dentro = 0
        self._esaurito = False
        self._chiuso = False
        self._guasto: BaseException | None = None
        self._segnale = threading.Condition()

    def lavora(self) -> None:
        try:
            self._gira()
        except BaseException as guasto:          # noqa: BLE001
            with self._segnale:
                self._guasto = guasto
                self._esaurito = True
                self._segnale.notify_all()

    def _gira(self) -> None:
        while True:
            with self._segnale:
                if not self._tocca_a_una_nuova():
                    self._esaurito = True
                    self._segnale.notify_all()
                    return
                indice = self._prossima
                voce = self._voci[indice] = _Voce(self._chiavi[indice])
                self._prossima += 1
                self._segnale.notify_all()
            self._prepara(indice, voce)

    def _tocca_a_una_nuova(self) -> bool:
        while not self._chiuso and not self._fermato() and self._prossima < len(self._chiavi):
            if self._prossima <= self._in_uso or (
                    self._prossima < self._in_uso + self._finestra
                    and self._dentro < self._tetto):
                return True
            self._segnale.wait(OGNI_QUANTO)
        return False

    def _prepara(self, indice: int, voce: _Voce) -> None:
        try:
            voce.testa, pezzi = self._leggi(voce.chiave)
            try:
                subito = bool(self._tutto_subito(voce.testa))
                with self._segnale:
                    voce.subito = subito
                    self._segnale.notify_all()
                    while not subito and self._serve(voce) and any(
                            not (altra.finita or altra.subito)
                            for suo, altra in self._voci.items() if suo < indice):
                        self._segnale.wait()
                if self._serve(voce):
                    for pezzo in pezzi:
                        if not self._metti(indice, voce, pezzo):
                            break
            finally:
                chiudi = getattr(pezzi, "close", None)
                if chiudi is not None:
                    chiudi()
        except BaseException as errore:          # noqa: BLE001
            voce.errore = errore
        finally:
            with self._segnale:
                voce.finita = True
                self._segnale.notify_all()

    def _serve(self, voce: _Voce) -> bool:
        return not self._chiuso and not voce.smetti

    def _metti(self, indice: int, voce: _Voce, pezzo) -> bool:
        peso = max(PESO_MINIMO, quanto_pesa(pezzo))
        with self._segnale:
            while self._serve(voce) and self._dentro >= self._tetto and (
                    indice != self._in_uso or voce.pezzi):
                self._segnale.wait()
            if not self._serve(voce):
                return False
            voce.pezzi.append((pezzo, peso))
            self._dentro += peso
            self._piu_pieno = max(self._piu_pieno, self._dentro)
            self._conti["deposito al massimo in MB"] = self._piu_pieno // PESO_MINIMO
            self._segnale.notify_all()
            return True

    def _inizia(self, indice: int) -> _Voce | None:
        with self._segnale:
            self._in_uso = indice
            self._segnale.notify_all()
            while indice not in self._voci:
                if self._guasto is not None:
                    raise self._guasto
                if self._esaurito:
                    return None
                self._segnale.wait()
            return self._voci[indice]

    def _prendi(self, voce: _Voce):
        with self._segnale:
            pronto = bool(voce.pezzi)
            while not voce.pezzi and not voce.finita:
                self._segnale.wait()
            if not voce.pezzi:
                return _FINITO
            pezzo, peso = voce.pezzi.popleft()
            self._dentro -= peso
            self._conti["già pronti" if pronto else "da aspettare"] += 1
            self._segnale.notify_all()
            return pezzo

    def _lascia(self, indice: int, voce: _Voce) -> None:
        with self._segnale:
            voce.smetti = True
            self._dentro -= sum(peso for _, peso in voce.pezzi)
            voce.pezzi.clear()
            del self._voci[indice]
            self._segnale.notify_all()

    def scorri(self, da_saltare: Callable[[], object]) -> Iterator:
        for indice, chiave in enumerate(self._chiavi):
            voce = self._inizia(indice)
            if voce is None:
                return
            saltata = False
            while not saltata and (pezzo := self._prendi(voce)) is not _FINITO:
                yield chiave, voce.testa, pezzo, None
                saltata = da_saltare() == chiave
            self._lascia(indice, voce)
            yield chiave, voce.testa, _FINITO, None if saltata else voce.errore

    def chiudi(self) -> None:
        with self._segnale:
            self._chiuso = True
            self._segnale.notify_all()


def _insieme(chiavi: list, leggi: Callable, fermato: Callable[[], bool], nome: str,
             insieme: int, tutto_subito: Callable[[object], bool],
             da_saltare: Callable[[], object], finestra: int, tetto: int,
             conti: dict[str, int]) -> Iterator:
    deposito = _Deposito(chiavi, leggi, fermato, tutto_subito, finestra, tetto, conti)
    fili = [threading.Thread(target=deposito.lavora, name=f"{nome}_{numero}", daemon=True)
            for numero in range(insieme)]
    try:
        for filo in fili:
            filo.start()
        yield from deposito.scorri(da_saltare)
    finally:
        deposito.chiudi()
        for filo in fili:
            if filo.ident is not None:
                filo.join()


__all__ = ["Esaurite", "Letture", "avanti", "quanto_pesa", "spazio_in_ram"]
