from __future__ import annotations

import contextlib
import json
import os
import threading
import time
from pathlib import Path

OGNI = 15.0
ALTRO = "altro"
MINIMO_DA_MOSTRARE = 0.01
QUANTI_DA_MOSTRARE = 5
VERSIONI_TENUTE = 4
SENZA_VERSIONE = "prima della 357"


def versione_di_adesso() -> str:
    from officina.programma.aggiornamenti import versione_attuale

    return versione_attuale()


class Cronometro:

    def __init__(self, posto: Path | None, ogni: float = OGNI, orologio=time.perf_counter,
                 versione: str | None = None):
        self.posto = Path(posto) if posto is not None else None
        self.ogni = ogni
        self.orologio = orologio
        self.secondi: dict[str, float] = {}
        self.scatti = 0
        self.versione = versione
        self.conti: dict[str, int] = {}
        self._prima: list[dict] = []
        self._inizio: float | None = None
        self._salvato = 0.0
        self._pila = threading.local()

    def comincia(self) -> None:
        self._inizio = self.orologio()
        self._salvato = self._inizio
        if self.posto is not None:
            self._prima = _da_ricordare(self.posto)

    def _figli(self) -> list:
        pila = getattr(self._pila, "valori", None)
        if pila is None:
            pila = self._pila.valori = []
        return pila

    @contextlib.contextmanager
    def passo(self, nome: str):
        pila = self._figli()
        partito = self.orologio()
        pila.append(0.0)
        try:
            yield
        finally:
            dentro = pila.pop()
            passati = self.orologio() - partito
            self.secondi[nome] = self.secondi.get(nome, 0.0) + max(0.0, passati - dentro)
            if pila:
                pila[-1] += passati

    def scorri(self, pezzi, nome: str):
        giro = iter(pezzi)
        while True:
            with self.passo(nome):
                try:
                    pezzo = next(giro)
                except StopIteration:
                    return
            yield pezzo

    def aggiungi(self, nome: str, secondi: float) -> None:
        if secondi > 0:
            self.secondi[nome] = self.secondi.get(nome, 0.0) + secondi

    def conta(self, nome: str, quanti: int = 1) -> None:
        self.conti[nome] = self.conti.get(nome, 0) + int(quanti)

    def scatto_fatto(self) -> None:
        self.fatti(self.scatti + 1)

    def fatti(self, scatti: int) -> None:
        self.scatti = scatti
        if self.orologio() - self._salvato >= self.ogni:
            self.salva()

    def salva(self) -> None:
        if self.posto is None or self._inizio is None:
            return
        adesso = self.orologio()
        self._salvato = adesso
        dati = {"scatti": self.scatti, "totale": round(adesso - self._inizio, 3),
                "secondi": {nome: round(valore, 3) for nome, valore in self.secondi.items()},
                "conti": dict(self.conti), "versione": self.versione, "prima": self._prima}
        provvisorio = self.posto.with_name(self.posto.name + ".nuovo")
        try:
            self.posto.parent.mkdir(parents=True, exist_ok=True)
            provvisorio.write_text(json.dumps(dati), encoding="utf-8")
            os.replace(provvisorio, self.posto)
        except OSError:
            pass


class OgniTanto:

    def __init__(self, fai, ogni: float = 0.5):
        self._fai = fai
        self._ogni = ogni
        self._ultima = 0.0

    def __call__(self, *argomenti) -> None:
        adesso = time.monotonic()
        if self._fai is not None and adesso - self._ultima >= self._ogni:
            self._ultima = adesso
            self._fai(*argomenti)


def passo(cronometro: Cronometro | None, nome: str):
    if cronometro is None:
        return contextlib.nullcontext()
    return cronometro.passo(nome)


def _leggi(posto: Path) -> dict | None:
    try:
        scritto = json.loads(Path(posto).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return scritto if isinstance(scritto, dict) else None


def _valida(misura, anche_a_meta: bool = False) -> bool:
    return (isinstance(misura, dict) and isinstance(misura.get("scatti"), int)
            and (misura["scatti"] > 0 or anche_a_meta) and isinstance(misura.get("totale"), (int, float))
            and misura["totale"] > 0 and isinstance(misura.get("secondi"), dict))


def _da_ricordare(posto: Path) -> list[dict]:
    scritto = _leggi(posto)
    if scritto is None:
        return []
    prima = scritto.get("prima")
    migliori: dict[str, dict] = {}
    for misura in [{k: v for k, v in scritto.items() if k != "prima"},
                   *(prima if isinstance(prima, list) else [])]:
        if not _valida(misura):
            continue
        quale = str(misura.get("versione") or SENZA_VERSIONE)
        if quale not in migliori or misura["scatti"] > migliori[quale]["scatti"]:
            migliori[quale] = {**misura, "versione": quale}
    return list(migliori.values())[:VERSIONI_TENUTE]


def _in_righe(misura: dict, etichette: dict[str, str], titolo: str) -> list[str]:
    scatti = misura["scatti"]
    conti = misura.get("conti") if isinstance(misura.get("conti"), dict) else {}
    quadri = conti.get("fotogrammi")
    righe = [f"{titolo} · {misura.get('versione') or SENZA_VERSIONE} · scatti {scatti}"
             + (f" · foto e fotogrammi {quadri} · secondi l'uno {misura['totale'] / quadri:.3f}"
                if isinstance(quadri, int) and quadri > 0 else "")
             + (f" · secondi per scatto {misura['totale'] / scatti:.3f}" if scatti else
                f" · secondi {misura['totale']:.0f}")]
    for nome, valore in sorted(misura["secondi"].items(), key=lambda voce: -float(voce[1])):
        righe.append(f"  {etichette.get(nome, nome)}: {float(valore):.1f} s · "
                     f"{float(valore) / misura['totale'] * 100:.1f}%")
    resto = misura["totale"] - sum(float(v) for v in misura["secondi"].values())
    righe.append(f"  altro: {max(0.0, resto):.1f} s")
    righe.extend(f"  {nome}: {valore}" for nome, valore in conti.items() if nome != "fotogrammi")
    return righe


def dettagli(posto: Path, etichette: dict[str, str]) -> list[str]:
    scritto = _leggi(posto)
    if scritto is None:
        return []
    righe = _in_righe(scritto, etichette, "ultima passata") if _valida(scritto, anche_a_meta=True) else []
    prima = scritto.get("prima")
    for misura in prima if isinstance(prima, list) else []:
        if _valida(misura):
            righe.extend(_in_righe(misura, etichette, "da confrontare"))
    return righe


def da_mostrare(posto: Path, etichette: dict[str, str]) -> str | None:
    try:
        scritto = json.loads(Path(posto).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(scritto, dict):
        return None
    totale = scritto.get("totale")
    secondi = scritto.get("secondi")
    scatti = scritto.get("scatti")
    if not isinstance(totale, (int, float)) or totale <= 0 or not isinstance(secondi, dict) \
            or not isinstance(scatti, int) or scatti <= 0:
        return None
    parti = {nome: float(valore) for nome, valore in secondi.items()
             if nome in etichette and isinstance(valore, (int, float)) and valore > 0}
    resto = totale - sum(parti.values())
    if resto > 0:
        parti[ALTRO] = resto
    ordinate = sorted(parti.items(), key=lambda voce: -voce[1])
    pezzi = []
    for nome, valore in ordinate[:QUANTI_DA_MOSTRARE]:
        quota = valore / totale
        if quota < MINIMO_DA_MOSTRARE:
            break
        etichetta = etichette.get(nome, "Altro")
        pezzi.append(f"{etichetta} {round(quota * 100)}%")
    if not pezzi:
        return None
    per_scatto = f"{totale / scatti:.2f}".replace(".", ",")
    quali = "sull'ultimo scatto" if scatti == 1 else f"sugli ultimi {scatti} scatti"
    return (f"Dove va il tempo, {quali} ({per_scatto} secondi{'' if scatti == 1 else " l'uno"}): "
            + " · ".join(pezzi) + ".")
